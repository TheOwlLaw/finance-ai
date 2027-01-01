import unittest
from analysis.dbc_quotes import adjustment, gap


class QuoteReplay(unittest.TestCase):
    def test_split_and_distribution(self):
        raw = {"DBC": {"a": {"o": 100}, "b": {"o": 50}},
               "SPY": {"a": {"o": 100}, "b": {"o": 100}}}
        factors = adjustment(raw, "a", "b", {"DBC": 1, "SPY": 1.01})
        first = {"DBC": {"ask": 100}, "SPY": {"ask": 100}}
        last = {"DBC": {"bid": 50}, "SPY": {"bid": 100}}
        self.assertAlmostEqual(gap(first, last, factors), -1)
        self.assertAlmostEqual(gap(first, last, factors, 20), 100*(9980/10020-1.01))

    def test_cross_both_spreads(self):
        quotes = {"DBC": {"ask": 100, "bid": 99}, "SPY": {"ask": 100, "bid": 99.9}}
        self.assertAlmostEqual(gap(quotes, quotes, {"DBC": 1, "SPY": 1}), -0.9)
