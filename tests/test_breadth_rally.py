import unittest

from finance_ai.breadth_rally import rallies, summarize
from finance_ai.breadth_credit import independent_starts


class RallyTests(unittest.TestCase):
    def test_every_sector_must_rise_and_dates_must_be_eligible(self):
        days = ['a','b','c','d']
        prices = {symbol:{d:dict(c=p) for d,p in zip(days,closes)}
                  for symbol,closes in [('A',[1,2,3,4]),('B',[1,1,2,3])]}
        self.assertEqual(rallies([1,2],days,prices,['A','B']),[2])
        self.assertEqual(independent_starts([126,127,146,147]),[126,147])

    def test_median_paired_difference_includes_cash(self):
        rows = [dict(spy=s,momentum=m,shadow=0,dbc=0)
                for s,m in [(.02,.01),(.10,.09),(-.30,0)]]
        summary = summarize(rows)
        self.assertEqual(summary['momentum']['wins'],1)
        self.assertAlmostEqual(summary['momentum']['median_gap_pp'],-1)
        self.assertEqual(summary['spy']['positive'],2)
        self.assertIsNone(summarize([])['momentum']['median_gap_pp'])
