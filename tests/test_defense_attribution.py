import unittest
from unittest.mock import patch
from analysis import defense_attribution as d


class Attribution(unittest.TestCase):
    def setUp(self):
        self.opening = {"SPY":dict(ap=100,bp=100)}
        self.raw = dict(first={"SPY":dict(ap=99,bp=99),"ITA":dict(ap=101,bp=99)},
                        last={"SPY":dict(ap=98,bp=98),"ITA":dict(ap=103,bp=101)})

    def calculate(self,entered,expected):
        with patch.object(d.n,"replay",return_value=dict(gap_pp=0,entered=entered)):
            return d.decompose(None,None,self.raw,self.opening,expected)

    def test_cash(self):
        r = self.calculate(False,2)
        self.assertAlmostEqual(r["skipped"],2)
        for key in ("net","sector","spread","fees","wait"):
            self.assertEqual(r[key],0)

    def test_fees_and_wait(self):
        r = self.calculate(True,100*(.999/1.001-.98))
        self.assertAlmostEqual(r["sector"],100*(1.02-98/99))
        self.assertAlmostEqual(r["wait"],100*(98/99-.98))
        self.assertAlmostEqual(r["spread"],-2)
        self.assertAlmostEqual(r["net"],r["fees"])

    def test_wrong_reference(self):
        with self.assertRaises(ValueError):
            self.calculate(False,1)

    def test_shift_and_best(self):
        r = d.breakdown([self.calculate(False,2),self.calculate(True,100*(.999/1.001-.98))])
        self.assertAlmostEqual(r["shift_avg"],1)
        self.assertLess(r["net_without_best"],0)
