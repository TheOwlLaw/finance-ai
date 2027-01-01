from datetime import timedelta
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from analysis import late_target_timing as t


class TimingTests(TestCase):
    def setUp(self):
        self.day = dict(date="2026-12-30", open="09:30", close="16:00")
        opened = t.study.stamp(self.day, "open")
        self.raw = {s:[dict(t="2026-12-30T05:00:00Z", o=100, c=100, h=110, l=90)]
                    for s in ("SPY","DIS")}
        self.minutes = {s:[dict(t=(opened+timedelta(minutes=m)).isoformat(), o=100)
                           for m in range(5,15)] for s in self.raw}

    def compare(self):
        return t.compare(self.day,self.raw,["DIS"],self.minutes)

    def test_matched_prices_and_costs(self):
        self.assertAlmostEqual(self.compare()["change_pp"],0)
        self.minutes["SPY"][0]["o"] = 110
        self.assertAlmostEqual(self.compare()["change_pp"],10*(1-100/110))
        self.assertEqual(self.raw["SPY"][0]["o"],100)

    def test_missing_duplicate_and_out_of_bounds(self):
        rows = self.minutes["DIS"]
        last = rows.pop()
        with self.assertRaises(ValueError):
            self.compare()
        for bad in (rows[0], dict(last,o=111), dict(last,o=float("nan"))):
            rows.append(bad)
            with self.assertRaises(ValueError):
                self.compare()
            rows.pop()

    def test_calendar_and_no_early_fetch(self):
        root = Path(__file__).resolve().parents[1]
        with patch.object(t.study,"session",return_value=("pending",None)), patch.object(t,"clients") as client:
            rows = t.report(root, lambda *args: self.fail())
            self.assertEqual(len(rows),19)
            self.assertEqual((rows[0]["session"],rows[-1]["session"]),("2026-12-30","2027-01-27"))
            client.assert_not_called()

    def test_retry_missing_minutes_and_reject_changed_source(self):
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock
        from analysis.forecast_watch import publish
        market = Mock(feed="sip")
        market.adjusted_minutes_batch.side_effect = [{}, self.minutes]
        with TemporaryDirectory() as tmp, patch.object(t, "clients", return_value=(None,market)):
            root = Path(tmp)
            folder = root/"research_runs/late-targets-v1"
            publish(folder/"2026-12-30.call.json", dict(records={"DIS":[]}))
            publish(folder/"2026-12-30.score.json", dict(raw=self.raw))
            with self.assertRaises(ValueError):
                t.measurement(root,self.day,publish)
            result = t.measurement(root,self.day,publish)
            self.assertEqual(result,t.measurement(root,self.day,None))
            self.assertEqual(market.adjusted_minutes_batch.call_count,2)
            with patch.object(t.study,"PIN","changed"), self.assertRaises(ValueError):
                t.measurement(root,self.day,None)
