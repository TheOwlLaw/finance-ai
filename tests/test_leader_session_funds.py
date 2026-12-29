from math import log
from unittest import TestCase
from analysis.leader_session_funds import decompose


class FundTests(TestCase):
    def setUp(self):
        self.days = list(range(42))
        self.bars = {"DBC":{0:{"o":100},21:{"o":80},41:{"c":100}},
                     "SPY":{0:{"o":100},21:{"o":100},41:{"c":100}}}

    def test_timing_and_extra_round_trip(self):
        parts,cost,net = decompose(self.days,self.bars,{0:("DBC",True),21:("DBC",False)})
        exposure,timing,mixed = parts["DBC"]
        self.assertTrue(mixed)
        self.assertAlmostEqual(exposure,0)
        self.assertAlmostEqual(timing,600*log(1.25))
        self.assertAlmostEqual(cost,600*log(999/1001))
        self.assertAlmostEqual(net,timing+cost)

    def test_no_choice_of_dates(self):
        self.bars["DBC"][41]["c"] = 90
        parts,cost,net = decompose(self.days,self.bars,{0:("DBC",True),21:("DBC",True)})
        exposure,timing,mixed = parts["DBC"]
        self.assertFalse(mixed)
        self.assertAlmostEqual(exposure,600*log(100/90))
        self.assertAlmostEqual(timing,0)
        self.assertAlmostEqual(net,exposure)
        self.assertAlmostEqual(cost,0)

    def test_cash_is_preserved(self):
        self.assertEqual(decompose(self.days,self.bars,{0:(None,False),21:("SPY",False)}),({},0,0))
        with self.assertRaises(ValueError):
            decompose(self.days,self.bars,{0:(None,True),21:("SPY",False)})
