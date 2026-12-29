import unittest
from analysis.peer_cost import factors, warnings, break_even


class PeerCost(unittest.TestCase):
    def test_fees(self):
        cash,spy = factors(1,1,10)
        self.assertAlmostEqual(cash,.999/1.001)
        self.assertAlmostEqual(spy,cash**2)

    def test_threshold(self):
        for k in (1,2):
            gross = factors(.98,1,0)[k-1]**4
            bps = break_even(100*(gross-1),4,k)
            self.assertAlmostEqual(factors(.98,1,bps)[k-1],1)
        self.assertLess(break_even(-2,4,1),0)

    def test_excludes_entry_exit_but_keeps_reselection(self):
        days = list(range(6))
        picks = {0:"DBC",2:"DBC",4:"SPY"}
        bars = {s:{d:dict(o=1,c=1) for d in days} for s in ("DBC","SPY")}
        self.assertEqual([t for t,*_ in warnings(days,picks,set(days),bars,2)],[1,2,3])
