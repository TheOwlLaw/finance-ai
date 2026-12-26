import unittest

from finance_ai.volatility_curve import simulate


class VolatilityCurveTests(unittest.TestCase):
    def test_inversion_applies_only_after_declared_lag(self):
        sessions = ['2026-01-05', '2026-01-06', '2026-01-07', '2026-01-08', '2026-01-09']
        prices = {day: {'o': 100, 'c': 100} for day in sessions}
        short = dict(zip(sessions, [10, 30, 10, 10, 10]))
        long = dict.fromkeys(sessions, 20)
        result = simulate(sessions, prices, short, long, ('2026-01-07', '2026-01-09'), 2, 10)
        self.assertEqual([(row['session'], row['side']) for row in result['fills']],
                         [('2026-01-07', 'buy'), ('2026-01-08', 'sell'),
                          ('2026-01-09', 'buy'), ('2026-01-09', 'sell')])
        self.assertEqual(result['risk_off_sessions'], 1)
        self.assertAlmostEqual(result['strategy']['total_return'], ((1 - .001) / (1 + .001)) ** 2 - 1)
        del short['2026-01-06']
        with self.assertRaisesRegex(ValueError, 'Missing delayed volatility observation'):
            simulate(sessions, prices, short, long, ('2026-01-07', '2026-01-09'), 2, 10)
