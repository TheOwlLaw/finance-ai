from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from analysis.forecast_watch import publish
from analysis.late_target_sector import compare, measure
from analysis.late_targets import DAY, BASKET


class SectorCheck(TestCase):
    def setUp(self):
        self.raw = {s: [dict(t=DAY+"T05:00:00Z", o=100, c=100 if s=="SPY" else 103)]
                    for s in (*BASKET, "SPY")}
        self.funds = {s: [dict(t=DAY+"T05:00:00Z", o=100, c=c)] for s,c in [("XLP",103),("XLC",100)]}

    def test_weight_and_cost(self):
        result = compare(self.raw, BASKET, DAY, self.funds)
        self.assertAlmostEqual(result["sector_minus_spy_pp"], 2)
        self.assertAlmostEqual(result["stock_minus_sector_pp"], 103*.999/1.001-102)
        self.funds["XLP"][0]["t"] = "2026-12-23T05:00:00Z"
        with self.assertRaises(ValueError):
            compare(self.raw, BASKET, DAY, self.funds)

    def test_retry_and_binding(self):
        broker, market = Mock(), Mock()
        broker.calendar.return_value = [dict(date=DAY,close="13:00")]
        market.daily_bars_batch.side_effect = [{}, self.funds]
        with TemporaryDirectory() as tmp, patch("analysis.late_target_sector.clients", return_value=(broker,market)):
            args = (Path(tmp), dict(raw=self.raw), BASKET, DAY)
            self.assertIsNone(measure(*args))
            with self.assertRaises(KeyError):
                measure(*args, publish)
            result = measure(*args, publish)
            self.assertEqual(result, measure(*args))
            self.raw["DIS"][0]["c"] = 120
            with self.assertRaises(ValueError):
                measure(*args)

    @patch("builtins.print")
    @patch("analysis.forecast_watch.late_target_sector.report")
    @patch("analysis.forecast_watch.late_target_study.report")
    @patch("analysis.forecast_watch.refresh")
    def test_watch_retries_missing_sectors_after_primary_scores(self, refresh, primary, sector, output):
        from analysis.forecast_watch import cycle
        refresh.return_value = "scored"
        primary.return_value = dict(counts=dict(scored=1, no_match=20))
        initial = dict(session=DAY, status="scored")
        follow = dict(session="2026-12-28", status="scored")
        sector.side_effect = [TimeoutError(), [initial], [initial, dict(follow, status="KeyError")],
                              [initial, follow]]
        with patch("analysis.late_target_timing.report", return_value=[dict(status="no_match")]*19):
            self.assertEqual([cycle() for _ in range(4)], [False, False, False, True])
        self.assertEqual(refresh.call_count, 12)
        self.assertEqual(primary.call_count, 4)
        sector.assert_called_with(Path.cwd(), publish)
