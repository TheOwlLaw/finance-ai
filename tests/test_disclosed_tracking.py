from unittest import TestCase
from analysis.disclosed_tracking import errors, summarize


class Tracking(TestCase):
    def test_shared_fund_keeps_both_weights_and_fallback(self):
        prices = {s:{"day":dict(o=100,c=v)} for s,v in
                  dict(A=101,B=105,C=97,SPY=100,F=103).items()}
        a,b = errors("day",prices,dict(A="F",B="F",C=None))
        self.assertAlmostEqual(a,1)
        self.assertAlmostEqual(b,1)

    def test_ties_do_not_count_as_closer(self):
        self.assertEqual(summarize([(1,1),(1,0),(1,5)]),
                         dict(days=3,spy=1,sector=2,closer=1))
        with self.assertRaises(ValueError):
            summarize([])
