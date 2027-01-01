import unittest
from math import log
from analysis.dbc_down_days import history, signal


class DownDayTests(unittest.TestCase):
    def test_down_only_and_prior_only(self):
        days = list(range(65))
        bars = {s:{d:{"c":100} for d in days} for s in ("SPY","DBC")}
        bars["SPY"][62]["c"] = 90
        bars["DBC"][62]["c"] = 95
        bars["DBC"][63]["c"] = 110
        bars["DBC"][64]["c"] = 1
        relative, down, count = history(days,bars,64)
        self.assertAlmostEqual(relative,log(1.1))
        self.assertAlmostEqual(down,log(.95))
        self.assertEqual(count,1)

    def test_bad_history(self):
        for sequence in ([1]*63,[1]*63+[0],[1]*63+[float("nan")]):
            with self.assertRaises(ValueError):
                signal(sequence,[1]*64)
