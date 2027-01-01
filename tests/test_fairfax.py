from unittest import TestCase
from analysis.fairfax import FUNDS, SOURCE, PIN, digest, load, score


class FairfaxTests(TestCase):
    def test_registration(self):
        self.assertEqual(digest(load(SOURCE)), PIN)
        self.assertFalse(load(SOURCE)["plan"]["orders"])

    def test_costs_and_controls(self):
        days = list(range(5))
        prices = {s: {i: dict(o=100,c=100) for i in days} for s in FUNDS}
        prices["UAA"][4]["c"] = 101
        result = score(days, prices, 10)
        self.assertAlmostEqual(result["excess"]["SPY"], .005*9990/10010)
        self.assertFalse(result["passed"])
        prices["UA"][4]["c"] = 104
        self.assertTrue(score(days, prices, 10)["passed"])
        prices["XLY"][4]["c"] = 103
        self.assertFalse(score(days, prices, 10)["passed"])
