import unittest

from finance_ai.sector_rotation import rebalance, simulate


class RotationTests(unittest.TestCase):
    def test_funded_switch_and_no_trade(self):
        values = {'A': 100, 'B': 0}
        self.assertEqual(rebalance(values, ['A'], .003), values)
        self.assertAlmostEqual(rebalance(values, ['B'], .003)['B'], 100 * .997 / 1.003)

    def test_prior_close_and_overnight_gap(self):
        days = ['2025-12-30', '2025-12-31', '2026-01-02', '2026-01-30', '2026-02-02']
        prices = {s: {d: dict(o=o, c=c) for d, (o, c) in zip(days, bars)}
                  for s, bars in {'A': [(1,1),(1,2),(2,1),(1,1),(3,4)],
                                  'B': [(1,1),(1,1),(1,5),(5,6),(6,3)]}.items()}
        book = simulate(days, prices, ['B','A'], days[2::2], 1, 1, 10)
        self.assertEqual(book['selections'], {days[2]: ['A'], days[4]: ['B']})
        self.assertAlmostEqual(book['total_return'], .75 * (.999 / 1.001)**2 - 1)
        with self.assertRaises(ValueError):
            simulate(days, prices, ['A'], days[2::2], 2, 1, 10)
