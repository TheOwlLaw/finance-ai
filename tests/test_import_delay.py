from unittest import TestCase

from finance_ai.import_delay import delayed


class DelayedTests(TestCase):
    def test_next_session_and_costs(self):
        days = ['2026-12-18', '2026-12-21', '2026-12-22']
        rows = [dict(day=day, change=.8) for day in days]
        prices = {s:{days[1]:dict(o=100), days[2]:dict(c=c)}
                  for s,c in [('DBC',102),('SPY',101)]}
        result = delayed(rows, days, prices, 2)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['start'], days[1])
        self.assertAlmostEqual(result[0]['net_pp'], 102*.999/1.001-101)
        self.assertAlmostEqual(result[0]['gross_pp'], 1)

    def test_reject_bad_grid(self):
        for grid in [['b','a'],['a','a']]:
            with self.assertRaises(ValueError):
                delayed([], grid, {}, 1)
