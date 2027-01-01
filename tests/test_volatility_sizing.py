from unittest import TestCase
from analysis.volatility_sizing import weight, simulate
from analysis.expiry_veto import simulate as original


class SizingTests(TestCase):
    def test_no_leverage_or_future_prices(self):
        days = list(range(22))
        bars = {}
        for s, factor in (("A",2),("B",.5),("SPY",1)):
            value = 100
            bars[s] = {}
            for i in days:
                value *= 1+(-1)**i*.01*factor
                bars[s][i] = {"c":value}
            bars[s][22] = {"c":float("nan")}
        self.assertAlmostEqual(weight(days,bars,"A"),.5)
        self.assertEqual(weight(days,bars,"B"),1)
        self.assertEqual(weight(days,bars,None),0)

    def test_full_size_tracks_original(self):
        days = list(range(8))
        bars = {s:{d:dict(o=50+d*n,c=51+d*n) for d in days}
                for n,s in enumerate(("A","B","SPY"),1)}
        targets = ["A","A","B",None,None,"SPY","B","B"]
        for cost in (0,10,30):
            base = original(days,bars,{d:(s,False) for d,s in enumerate(targets)},cost)["base"]
            net, dd = simulate(days,bars,{d:(s,float(bool(s))) for d,s in enumerate(targets)},cost)
            self.assertAlmostEqual(net,base["net"])
            self.assertAlmostEqual(dd,base["drawdown"])

    def test_partial_turnover_charged_once(self):
        bars = {"A":{0:dict(o=100,c=100),1:dict(o=100,c=100)}}
        net,_ = simulate([0,1],bars,{0:("A",.5),1:("A",.25)},10)
        self.assertAlmostEqual(net,-.001/1.0005)
        with self.assertRaises(ValueError):
            simulate([0,1],bars,{0:("A",1.1)},10)
