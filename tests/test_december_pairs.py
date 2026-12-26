from unittest import TestCase
from analysis.december_pairs import returns


class PairReplay(TestCase):
    def test_adjustment_and_two_fees(self):
        entry = {s: {"ask": 100} for s in ("DBC", "SPY")}
        end = {"DBC": {"bid": 100}, "SPY": {"bid": 99}}
        moves = returns(entry, end, {"DBC": 1, "SPY": 100/99}, 10)
        self.assertAlmostEqual(moves["DBC"], moves["SPY"])
        self.assertAlmostEqual(moves["DBC"], -0.1998002)
