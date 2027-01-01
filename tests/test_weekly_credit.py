import unittest
from analysis.weekly_credit import signal, targets


class WeeklyCreditTests(unittest.TestCase):
    def test_cutoff_and_ratio(self):
        days = list(range(128))
        bars = {s: {d: {"c": 100} for d in days} for s in ("HYG", "SPY", "IEI")}
        bars["SPY"][126]["c"] = 98
        bars["HYG"][121]["c"] = 99
        bars["IEI"][126]["c"] = 102
        bars["HYG"][127]["c"] = 200
        equity, credit = signal(days, bars, 126)
        self.assertAlmostEqual(equity, -0.02)
        self.assertAlmostEqual(credit, (100/99)/1.02-1)
        with self.assertRaises(ValueError):
            signal(days, bars, 125)

    def test_both_conditions_required(self):
        self.assertEqual(targets("DBC", -0.01, 0.01), ("DBC", "SPY"))
        self.assertEqual(targets(None, -0.01, -0.01), (None, None))
        self.assertEqual(targets("DBC", 0, -0.01), ("SPY", "SPY"))
