from unittest import TestCase
from finance_ai.growth_cross import cross, effects


class GrowthTests(TestCase):
    def test_order_average(self):
        result = effects({'QQQ/QQQ':10,'QQQ/VUG':8,'VUG/QQQ':5,'VUG/VUG':1})
        self.assertEqual(result,dict(signal=-6,asset=-3,total=-9))

    def test_execution_fund_does_not_change_decisions(self):
        days = list(range(21))
        bars = {s:{d:dict(o=100,c=p) for d in days}
                for s,p in [('SPY',100),('QQQ',110),('VUG',90)]}
        decisions = {s:(dict.fromkeys(days,t),dict.fromkeys(days,[]))
                     for s,t in [('QQQ','QQQ'),('VUG','SPY')]}
        result = cross(days,bars,decisions)
        self.assertEqual(result['changed'],21)
        self.assertGreater(result['gaps']['QQQ/QQQ'],0)
        self.assertLess(result['gaps']['QQQ/VUG'],0)
        self.assertEqual(result['gaps']['VUG/QQQ'],0)
        self.assertEqual(result['gaps']['VUG/VUG'],0)
