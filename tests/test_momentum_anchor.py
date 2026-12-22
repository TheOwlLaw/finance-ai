from unittest import TestCase

from analysis.momentum_anchor import diagnostic, schedule


class AnchorTest(TestCase):
    def setUp(self):
        self.rule = dict(lookback=3, rebalance_sessions=1, symbols=["SPY", "DBC"])
        self.bars = {s: {i: {"c": 100} for i in range(6)} for s in self.rule["symbols"]}

    def test_one_trough_does_not_drive_median(self):
        self.bars["DBC"][1]["c"] = 80
        self.bars["DBC"][5]["c"] = 500
        rows = list(schedule(range(6), self.bars, self.rule))
        self.assertEqual(rows, [(5, "DBC", None, "SPY")])

    def test_strict_majority(self):
        for i in (0, 2):
            self.bars["DBC"][i]["c"] = 80
        self.assertEqual(list(schedule(range(6), self.bars, self.rule)),
                         [(5, None, "DBC", "DBC")])
        with self.assertRaises(ValueError):
            diagnostic(range(4), self.bars, self.rule)
