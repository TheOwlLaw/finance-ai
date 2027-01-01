from collections import Counter
from math import log, log1p
from statistics import mean
from unittest import TestCase

from analysis.rotation_timing import annual, attribution, controls, fills
from analysis.expiry_veto import simulate


class TimingTests(TestCase):
    def test_preserve_cash_turnover_and_uniqueness(self):
        orders = ["GLD", "GLD", None, "SPY", "DBC", None]
        shifts = list(controls(orders))
        self.assertTrue(shifts)
        self.assertEqual(len(shifts),len(set(shifts)))
        for shift in shifts:
            self.assertEqual(fills(shift),fills(orders))
            self.assertEqual(Counter(shift),Counter(orders))
        self.assertEqual(list(controls(["SPY"]*5)),[])

    def test_matches_daily_engine_and_log_decomposition(self):
        orders = ["GLD", "GLD", None, "SPY", "DBC", None]
        days = list(range(126))
        bars = {s:{d:dict(o=100+i*d/100,c=101+i*d/100) for d in days}
                for i,s in enumerate(["GLD","DBC","SPY"],1)}
        def check(book):
            schedule = {d:(s,False) for d,s in zip(days[::21],book)}
            net = simulate(days,bars,schedule,10)["base"]["net"]
            rate = annual(book,days,bars,21,10)
            self.assertAlmostEqual(rate,100*((1+net)**2-1))
            return 100*log1p(rate/100)
        expected = check(orders)-mean(check(s) for s in controls(orders))
        self.assertAlmostEqual(sum(attribution(orders,days,bars,21)),expected)
        self.assertAlmostEqual(annual(["SPY"]*6,days,bars,21,10),
            100*((bars["SPY"][125]["c"]/100*.999/1.001)**2-1))
