from unittest import TestCase
from analysis.timing_attribution import compare, frozen
from analysis.volatility_sizing import simulate


class AttributionTests(TestCase):
    def test_matches_daily_cash_book(self):
        days = list(range(10))
        bars = {s:{d:dict(o=100+d*i,c=101+d*i) for d in days}
                for s,i in (("SPY",1),("DBC",-1))}
        choices = ["DBC","DBC",None,"SPY","DBC"]
        schedule = {i*2:(s,float(bool(s))) for i,s in enumerate(choices)}
        for cost in (0,10,30):
            actual = compare(days,bars,choices,2,cost)
            self.assertAlmostEqual(actual["actual"],simulate(days,bars,schedule,cost)[0])
            self.assertAlmostEqual(actual["static"],frozen(days,bars,{"DBC":.6,"SPY":.2,None:.2},cost))

    def test_constant_choice_has_no_timing_advantage(self):
        bars = {"SPY":{d:dict(o=100+d,c=101+d) for d in range(4)}}
        result = compare(list(range(4)),bars,["SPY"]*4,1,10)
        self.assertEqual(result["above"],0)
        self.assertAlmostEqual(result["actual"],result["spy"])
        with self.assertRaises(ValueError):
            compare([0,1,2],bars,["SPY"]*2,2,10)
