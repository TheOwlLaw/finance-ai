from datetime import timedelta
from unittest import TestCase
from analysis.disclosed_spreads import compare, split, q


def quote(at, half):
    return {"bp":100-half, "ap":100+half, "bs":1, "as":1,
            "t":(at-timedelta(seconds=1)).isoformat()}


class SpreadRankTests(TestCase):
    def setUp(self):
        self.first = {s:quote(q.ENTRY,v) for s,v in
                      zip(["SPY","B","A","C","D"], [.01,.03,.01,.02,.4])}

    def test_odd_middle_and_rejected_symbols_excluded(self):
        self.assertEqual(split(self.first,q.ENTRY,["B","A","C","D","E"]), (["A"],["B"]))
        self.assertEqual(split(self.first,q.ENTRY,["A"]), ([],[]))

    def test_ties_and_missing_exit(self):
        self.first["B"] = self.first["A"]
        self.assertEqual(split(self.first,q.ENTRY,["B","A"]), (["A"],["B"]))
        last = {s:quote(q.END,.01) for s in ["SPY","A","B"]}
        raw = dict(first=self.first,last=last)
        self.assertAlmostEqual(compare(raw,q.ENTRY,q.END,["A","B"])["net"],0)
        del last["B"]
        self.assertIsNone(compare(raw,q.ENTRY,q.END,["A","B"]))
