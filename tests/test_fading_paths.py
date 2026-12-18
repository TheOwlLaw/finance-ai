import unittest

from finance_ai.fading_paths import outcome, paths, summarize


class PathTests(unittest.TestCase):
    def setUp(self):
        self.days = list(range(23))
        self.bars = {s: {d: dict(o=100, c=103) for d in self.days} for s in ('DBC', 'SPY')}
        self.bars['DBC'][1]['c'] = 90
        self.bars['DBC'][22]['c'] = 1
        self.row = outcome(self.days, self.bars, 0, 'DBC', 10)

    def test_cost_and_boundaries(self):
        low, spy = paths(self.days, self.bars, self.row, 10)
        self.assertAlmostEqual(low, 90*.999/100.1-1)
        self.assertEqual(spy, 0)
        summary = summarize(self.days, self.bars, [self.row], 10)
        self.assertEqual(summary['recovered_to_profit'], 1)
        self.assertEqual(summary['deeper_than_spy'], 1)

    def test_wrong_endpoint(self):
        with self.assertRaises(ValueError):
            paths(self.days, self.bars, dict(self.row, exit=20), 10)
        self.assertEqual(summarize([], {}, [], 10), dict(n=0))
