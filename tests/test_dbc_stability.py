from unittest import TestCase
from analysis.dbc_stability import stress


def panel(**series):
    return {s:{i:{"c":v} for i,v in enumerate(prices)} for s,prices in series.items()}


class StabilityTests(TestCase):
    def test_common_move_removed_from_both(self):
        prices = panel(DBC=[100,200,220], SPY=[100,200,210])
        baseline, worst, flips = stress([0,1,2], prices, 2)
        self.assertAlmostEqual(baseline[0], 10)
        self.assertEqual(worst, (0,2,"SPY"))
        self.assertEqual(flips, 1)

    def test_cash_floor_and_cutoff(self):
        prices = panel(DBC=[100,150,120,500], SPY=[100,90,70,1])
        _, worst, flips = stress([0,1,2], prices, 2)
        self.assertAlmostEqual(worst[0], -20)
        self.assertEqual(worst[1:], (1,"cash"))
        self.assertEqual(flips, 1)
        with self.assertRaises(ValueError):
            stress([0,1], prices, 2)
