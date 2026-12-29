import unittest
from unittest.mock import patch
from analysis.daily_relative_wins import wins, switches


class DailyWins(unittest.TestCase):
    def test_only_recent_strict_wins(self):
        self.assertEqual(wins([1, 10, 12, 12], [2, 20, 22, 22], 2), 1)
        with self.assertRaises(ValueError):
            wins([1, 2], [2, 3], 2)

    def test_open_day_close_excluded(self):
        days = list(range(5))
        bars = {s: {i: {"c": v} for i,v in enumerate(values)}
                for s,values in {"DBC":[5,4,3,4,100], "SPY":[1]*5}.items()}
        with patch("analysis.daily_relative_wins.calls", return_value=[(4, ("DBC", False))]):
            self.assertEqual(dict(switches(days, bars, {"rebalance_sessions":3}))[4], ("DBC", True))
