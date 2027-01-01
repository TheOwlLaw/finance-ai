from datetime import datetime, timedelta, timezone
from unittest import TestCase

from analysis.missed_window import estimate, opportunities


class MissedWindow(TestCase):
    def test_first_joint_offset_only(self):
        asks = {"DBC":{0:100, 1:50, 87:3}, "SPY":{0:100, 87:1}}
        result = estimate(asks, {"DBC":101, "SPY":102},10)
        self.assertEqual(result["offsets"],1)
        self.assertAlmostEqual(result["gap_pp"],-1/1.001)
        self.assertAlmostEqual(result["returns"]["DBC"],101/1.001-100)

    def test_ask_and_no_common_quote(self):
        start = datetime(2026,12,24,14,35,tzinfo=timezone.utc)
        rows = [dict(t=(start-timedelta(seconds=10)).isoformat(),bp=100,ap=100.01)]
        values = opportunities(rows,start,600,dict(max_quote_age_seconds=15,max_spread_bps=15),5,asks=True)
        self.assertEqual(values,{0:100.01})
        result = estimate({"DBC":values, "SPY":{1:101}},{"DBC":101,"SPY":100},10)
        self.assertEqual(result,dict(offsets=0))
