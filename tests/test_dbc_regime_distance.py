import unittest
import numpy as np
from analysis.dbc_regime_distance import neighbors, sample, gap


class DistanceTests(unittest.TestCase):
    def test_separation_and_no_future(self):
        values = {i:np.array([v]) for i,v in
                  [(300,0),(301,0),(153,0),(152,1),(151,2),(131,3),(110,4)]}
        self.assertEqual(neighbors(values,300),[152,131,110])

    def test_entry_day_cannot_change_signal(self):
        days = list(range(128))
        bars = {s:{i:dict(c=100+i if s=="DBC" else 100) for i in days}
                for s in ("DBC","SPY")}
        plan = dict(symbols=list(bars),lookback=126,kind="momentum")
        before = sample(days,bars,plan)[127]
        bars["DBC"][127]["c"] = 1
        np.testing.assert_equal(before,sample(days,bars,plan)[127])

    def test_matched_costs_and_exit(self):
        days = list(range(22))
        bars = {s:{0:{"o":100},20:{"c":105 if s=="DBC" else 100},21:{"c":1}}
                for s in ("SPY","DBC")}
        self.assertAlmostEqual(gap(days,bars,0),5*.999/1.001)
