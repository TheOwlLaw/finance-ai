from math import exp
from unittest import TestCase
from analysis.rerank_disagreements import contributions


class AttributionTests(TestCase):
    def setUp(self):
        self.days = list(range(42))
        self.bars = {s:{d:dict(o=1,c=1) for d in self.days} for s in ("A","SPY")}

    def test_overnight_and_switch_charged_once(self):
        self.bars["A"][21]["o"] = 1.25
        rows = contributions(self.days,self.bars,{0:("SPY","A"),21:("SPY","SPY")},10)
        self.assertAlmostEqual(exp(rows[0][1]),1.25)
        self.assertAlmostEqual(exp(rows[1][1]),.999/1.001)

    def test_cash_then_final_liquidation(self):
        self.bars["A"][41]["c"] = 1.2
        rows = contributions(self.days,self.bars,{0:(None,None),21:(None,"A")},30)
        self.assertEqual(rows[0][1],0)
        self.assertAlmostEqual(exp(rows[1][1]),1.2*.997/1.003)

    def test_incomplete_rotation(self):
        with self.assertRaises(ValueError):
            contributions(self.days[:-1],self.bars,{},10)
