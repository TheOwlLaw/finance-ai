from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch, Mock

from analysis.late_purchases import START, select, session, report, score, stamp, review


class LatePurchases(TestCase):
    day = dict(date="2026-12-30",open="09:30",close="16:00")
    cutoff = START+timedelta(hours=19)

    def row(self, hour):
        return dict(symbol="ABC",speaker="Rep. Example",url="https://example.org/"+str(hour),
                    observed=(START+timedelta(hours=hour)).isoformat(),published=START.isoformat())

    def test_boundary_and_repeat(self):
        self.assertFalse(select([self.row(6),self.row(20)],START,self.cutoff))
        self.assertIn("ABC",select([self.row(19)],START,self.cutoff))
        self.assertFalse(select([self.row(20),self.row(19)],self.cutoff,self.cutoff+timedelta(days=1)))
        self.assertEqual(len(report(Path.cwd())),19)

    def test_no_backdating(self):
        with TemporaryDirectory() as tmp:
            now = stamp(self.day,"open")-timedelta(minutes=15)
            self.assertEqual(session(Path(tmp),self.day,START,self.cutoff,now,True),("missed",None))

    def test_saved_call_and_score(self):
        broker,market = Mock(),Mock(feed="sip")
        market.feed="sip"
        entry = stamp(self.day,"open")+timedelta(minutes=7)
        market.adjusted_minutes_batch.return_value = {s:[dict(t=entry.isoformat(),o=100)] for s in ("ABC","SPY")}
        market.daily_bars_batch.return_value = {s:[dict(t="2026-12-30T05:00:00Z",o=100,c=c)] for s,c in (("ABC",101),("SPY",100))}
        with TemporaryDirectory() as tmp, patch("analysis.late_purchases.clients",return_value=(broker,market)), patch("analysis.late_purchases.reports",return_value=[self.row(10)]) as source, patch("analysis.late_purchases.utc_now") as clock:
            def run(now):
                clock.return_value=now
                broker.clock.return_value={"timestamp":now.isoformat()}
                return session(Path(tmp)/"research_runs/late-purchases-v1",self.day,START,self.cutoff,now,True)
            self.assertEqual(run(self.cutoff)[0],"pending")
            due=stamp(self.day,"close")+timedelta(minutes=16)
            self.assertAlmostEqual(run(due)[1],101*.999/1.001-100)
            self.assertEqual(run(due)[0],"scored")
            source.assert_called_once()
            market.daily_bars_batch.assert_called_once()
            with patch("analysis.late_purchases.schedule",return_value=[(self.day,self.cutoff)]):
                rows, details = review(Path(tmp),None)
                self.assertEqual(details[0]["Ticker"],"ABC")
                self.assertAlmostEqual(details[0]["Gap vs SPY (pp)"],rows[0]["gap_pp"])
                source.return_value = [self.row(11)]
                rows, details = review(Path(tmp),None)
                self.assertEqual(rows[0]["status"],"receipt mismatch")
                self.assertIsNone(rows[0]["gap_pp"])
                self.assertFalse(details)
            market.adjusted_minutes_batch.return_value["ABC"]=[]
            with self.assertRaises(ValueError):
                score(self.day,["ABC"],dict(minutes=market.adjusted_minutes_batch.return_value,daily=market.daily_bars_batch.return_value))
