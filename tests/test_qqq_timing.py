import unittest

from analysis.qqq_timing import blocks, fit, state


class TimingTests(unittest.TestCase):
    def test_entry_close_excluded_and_partial_block_dropped(self):
        days = list(range(105))
        bars = {s: {d: {"o": 1, "c": 1} for d in days}
                for s in ("QQQ", "SPY", "TLT", "IEF")}
        bars["QQQ"][64]["c"] = 3
        bars["QQQ"][84]["c"] = 2
        self.assertEqual(list(blocks(days, bars)), [(64, (False, False), True)])
        with self.assertRaises(ValueError):
            state(days, bars, 63)

    def test_small_groups_shrink_toward_pooled_rate(self):
        base, rates = fit([(1, "a", True), (2, "b", False)])
        self.assertEqual(base, .5)
        self.assertAlmostEqual(rates["a"], 6/11)
        self.assertAlmostEqual(rates["b"], 5/11)
