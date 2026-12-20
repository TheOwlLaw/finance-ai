from math import log
from unittest import TestCase

from analysis.holding_attribution import split


class HoldingTests(TestCase):
    def test_switch_gap_belongs_to_outgoing_fund(self):
        bars = {"A": {1: dict(o=10, c=10), 2: dict(o=20, c=1)},
                "SPY": {1: dict(o=10, c=10), 2: dict(o=10, c=20)}}
        buckets, fee = split([1, 2], bars, {1: ("A", None), 2: (None, None)}, 10)
        self.assertAlmostEqual(buckets["A"][0], log(2))
        self.assertAlmostEqual(buckets["cash"][1], -log(2))
        self.assertEqual(fee, 0)

    def test_cash_saves_benchmark_costs(self):
        buckets, fee = split([1], {"SPY": {1: dict(o=1, c=1)}}, {1: (None, None)}, 10)
        self.assertAlmostEqual(fee, log(1.001 / .999))
        self.assertEqual(buckets["cash"][2], 1)
