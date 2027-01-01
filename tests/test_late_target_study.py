from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from analysis.forecast_watch import publish
from analysis.late_target_study import schedule, session, stamp


class ForwardBasketTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        days = list(schedule(Path(__file__).resolve().parents[1]))
        self.assertEqual(len(days),21)
        self.day, self.cutoff = days[0]
        self.assertEqual(self.day["date"],"2026-12-28")
        self.assertEqual(self.cutoff.date().isoformat(),"2026-12-25")
        self.broker, self.market = Mock(),Mock()
        self.broker.calendar.return_value = [self.day]

    def run_at(self, now, records):
        self.broker.clock.return_value = dict(timestamp=now.isoformat())
        with (patch("analysis.late_target_study.utc_now",return_value=now),
              patch("analysis.late_target_study.clients",return_value=(self.broker,self.market)),
              patch("analysis.late_target_study.late_targets.inputs",return_value=records)):
            return session(self.root,self.day,self.cutoff,now,publish)

    def test_missed_never_backfills(self):
        self.assertEqual(self.run_at(self.cutoff-timedelta(seconds=1),{})[0],"future")
        deadline = stamp(self.day,"open")-timedelta(minutes=15)
        self.assertEqual(self.run_at(deadline,{"DIS":[]})[0],"missed")
        self.assertFalse(list(self.root.iterdir()))
        self.broker.clock.assert_not_called()

    def test_empty_stays_empty(self):
        self.assertEqual(self.run_at(self.cutoff,{})[0],"no_match")
        self.assertEqual(self.run_at(stamp(self.day,"close"),{"DIS":[]})[0],"no_match")
        self.market.daily_bars_batch.assert_not_called()

    def test_only_first_registration_and_complete_prices(self):
        self.assertEqual(self.run_at(self.cutoff,{"DIS":[]})[0],"pending")
        due = stamp(self.day,"close")+timedelta(minutes=16)
        self.assertEqual(self.run_at(due-timedelta(seconds=1),{})[0],"pending")
        raw = {s:[dict(t="2026-12-28T05:00:00Z",o=100,c=c)] for s,c in [("DIS",101),("SPY",100)]}
        self.market.daily_bars_batch.return_value = {"DIS":raw["DIS"]}
        with self.assertRaises(KeyError):
            self.run_at(due,{})
        self.market.daily_bars_batch.return_value = raw
        status, gap = self.run_at(due,{})
        self.assertEqual(status,"scored")
        self.assertAlmostEqual(gap,101*.999/1.001-100)
        self.assertEqual(session(self.root,self.day,self.cutoff,due),(status,gap))
        self.assertEqual(self.market.daily_bars_batch.call_count,2)

class ReceiptTests(TestCase):
    def test_first_version_and_boundaries(self):
        from analysis.late_targets import receipt_counts, CUTOFF
        start = CUTOFF - timedelta(days=1)
        def row(article, hours):
            return article, start.isoformat(), (start+timedelta(hours=hours)).isoformat()
        rows = [row("a",6), row("a",9), row("b",24), row("c",25), row("d",-1)]
        counts = receipt_counts(rows, [CUTOFF, start])
        self.assertEqual(counts[CUTOFF], {"By cutoff":2, "After cutoff":1, "Timing eligible":1})
        self.assertEqual(sum(counts[start].values()), 0)
