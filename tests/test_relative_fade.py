from unittest import TestCase
from analysis.relative_fade import weak, period, episodes

PLAN = dict(lookback=126, rebalance_sessions=21, kind="momentum", symbols=["DBC","SPY"])


class RelativeFade(TestCase):
    def test_nonoverlapping_full_holds(self):
        from unittest.mock import patch
        days = [f"2025-{i:03}" for i in range(170)]
        prices = {s:{d:dict(o=100, c=100+i) for i,d in enumerate(days)} for s in PLAN["symbols"]}
        with patch("analysis.relative_fade.weak", return_value=True):
            rows = list(episodes(days, prices, PLAN))
        self.assertEqual([r["entry"] for r in rows], [days[127], days[148]])
        self.assertEqual(rows[1]["exit"], days[168])

    def test_requires_majority_and_net_underperformance(self):
        history = {"SPY":[100]*127, "DBC":[90]*116+list(range(120,109,-1))}
        self.assertTrue(weak(history, PLAN))
        history["DBC"][-1] = 121
        self.assertFalse(weak(history, PLAN))
        history["DBC"][-11:] = [120,100,101,102,103,104,105,106,107,108,109]
        self.assertFalse(weak(history, PLAN))

    def test_complete_blocks_and_next_open(self):
        days = list(range(168))
        prices = {s:{d:dict(o=100, c=100) for d in days} for s in PLAN["symbols"]}
        for i in range(127):
            prices["DBC"][i]["c"] = 90 if i<116 else 236-i
        prices["DBC"][147]["c"] = 120
        rows = list(period(days, prices, PLAN, 127, 168, 0))
        self.assertEqual(len(rows), 21)
        self.assertEqual(rows[0]["total"], 1)
        self.assertAlmostEqual(rows[0]["original"], .2)
        self.assertAlmostEqual(rows[0]["filtered"], 0)
