import unittest
from unittest.mock import patch
from analysis import defense_timing as d


class Timing(unittest.TestCase):
    def setUp(self):
        self.a = d.n.parse_timestamp("2026-12-28T14:35Z")
        self.b = self.a+375*d.n.MIN
        self.early = dict(first={"SPY":dict(bp=100,ap=100)},last={"SPY":dict(bp=99,ap=99),"ITA":dict(bp=101)})
        self.late = dict(first={"ITA":dict(ap=100)},last=self.early["last"])

    def test_cash_and_waiting(self):
        with patch.object(d.n,"replay",side_effect=[dict(gap_pp=1,entered=0),dict(gap_pp=0,entered=1)]):
            a,b = d.fixed_start(self.a,self.b,self.early,self.late)
        self.assertAlmostEqual(a,1)
        self.assertAlmostEqual(b,100*(1.01*.999/1.001-.99))

    def test_missing_exit(self):
        with patch.object(d.n,"replay",return_value=dict(gap_pp=None,entered=1)):
            self.assertIsNone(d.fixed_start(self.a,self.b,self.early,self.late))

    def test_counts(self):
        valid = dict(status="measured",spy=1,industrials=1,won=True)
        bad = dict(status="unpaired")
        stats = d.results([(valid,bad,None),(bad,valid,(0,1)),(valid,valid,(1,1))])
        self.assertEqual((stats["common"],stats["lost"],stats["added"]["paired"]),(1,1,1))
        self.assertEqual(stats["cash"],[.5,1])
