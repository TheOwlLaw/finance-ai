from unittest import TestCase

from analysis.skip_month import choices, compare


class SkipTests(TestCase):
    def test_same_start_different_end(self):
        strategy = dict(symbols=["DBC", "SPY"], lookback=126, kind="momentum")
        days = list(range(127))
        bars = {s: {d: {"c": 100} for d in days} for s in strategy["symbols"]}
        bars["SPY"][105]["c"] = 110
        bars["DBC"][126]["c"] = 120
        self.assertEqual(choices(days, bars, strategy), ("DBC", "SPY"))
        bars["SPY"][105]["c"] = 95
        self.assertEqual(choices(days, bars, strategy), ("DBC", None))
        with self.assertRaises(ValueError):
            choices(days[1:], bars, strategy)

    def test_identical_schedules_with_costs(self):
        days = list(range(50))
        bars = {"SPY": {d: dict(o=100 + d, c=101 + d) for d in days}}
        calls = {d: ("SPY", "SPY") for d in days}
        self.assertEqual(compare(days, bars, calls, 30), [(0, 0), (0, 0)])
