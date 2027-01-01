import unittest
from analysis.dbc_correlation import prior_correlation, split


class CorrelationTests(unittest.TestCase):
    def setUp(self):
        self.days = [f"{i:03}" for i in range(110)]
        self.bars = {s: {i: {"c": 100 + int(i) % 2} for i in self.days} for s in ("DBC", "SPY")}

    def test_entry_and_later_prices_excluded(self):
        self.bars["DBC"]["064"]["c"] = 500
        self.assertAlmostEqual(prior_correlation(self.days, self.bars, 64), 1)
        with self.assertRaises(ValueError):
            prior_correlation(self.days, self.bars, 63)

    def test_overlap_removed_before_grouping(self):
        self.bars["DBC"]["064"]["c"] = 500
        self.assertLess(prior_correlation(self.days, self.bars, 65), 0)
        rows = [("a", "064", "085", {}), ("b", "065", "086", {}), ("c", "085", "106", {})]
        groups = split(self.days, self.bars, rows)
        self.assertEqual(groups[True], [rows[0]])
        self.assertEqual(groups[False], [rows[2]])

    def test_rank_direction(self):
        from analysis.dbc_correlation import association
        self.bars["DBC"]["064"]["c"] = 500
        rows = [("a", "064", "085", {"DBC":1.1,"SPY":1}),
                ("b", "085", "106", {"DBC":0.9,"SPY":1})]
        self.assertAlmostEqual(association(self.days, self.bars, rows), 1)
