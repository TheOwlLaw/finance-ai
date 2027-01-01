from unittest import TestCase
from analysis.selector_weights import weights, rebalance, simulate, relative


class SelectorWeights(TestCase):
    def test_duplicate_fund(self):
        mix,top = weights(["QQQ"]*9+["SPY"]*7+["Momentum"]*5,"SPY")
        self.assertEqual(mix,dict(QQQ=9/21,SPY=12/21))
        self.assertEqual(top,dict(QQQ=1))

    def test_cash_votes(self):
        mix,top = weights(["QQQ"]*8+["Momentum"]*13,None)
        self.assertEqual(mix,dict(QQQ=8/21))
        self.assertFalse(top)

    def test_no_turnover(self):
        self.assertEqual(rebalance(100,dict(SPY=50),dict(SPY=.5),.003),100)

    def test_self_financing(self):
        value = rebalance(100,dict(SPY=60,QQQ=40),dict(SPY=.3,QQQ=.7),.003)
        self.assertAlmostEqual(value+.003*(abs(.3*value-60)+abs(.7*value-40)),100)

    def test_open_and_final_sale(self):
        years,_ = simulate(["2025-12-31","2026-01-02"],{"SPY":{
            "2025-12-31":dict(o=10,c=20),"2026-01-02":dict(o=20,c=30)}},
            {"2025-12-31":dict(SPY=1)},10)
        self.assertAlmostEqual(years["2025"],2/1.001)
        self.assertAlmostEqual(years["2026"],3*.999/1.001)

    def test_drop_best_relative_year(self):
        change,without = relative({"a":2,"b":1.5},{"a":1,"b":1})
        self.assertAlmostEqual(change,50)
        self.assertAlmostEqual(without,-25)
