from math import log
from unittest import TestCase
from finance_ai.overnight_stress import holdings, relative


class StressTests(TestCase):
    def test_merge_repeated_picks_and_include_exit_gap(self):
        run = dict(end='c',decisions=[dict(fill_session=d,target=s)
                   for d,s in zip('abc',['GLD','GLD',None])])
        bars = {'GLD':{'a':dict(o=100),'c':dict(o=150)},
                'SPY':{'a':dict(o=100),'c':dict(o=120,c=110)}}
        first,last = holdings(run,bars)
        self.assertAlmostEqual(first['gross'],log(150/120))
        self.assertAlmostEqual(last['gross'],log(120/110))
        self.assertEqual(last['field'],'c')

    def test_substitution_merges_adjacent_spy_and_reprices_cost(self):
        rows = [dict(symbol=s,gross=g) for s,g in [('SPY',0),('GLD',.1),('SPY',0)]]
        self.assertAlmostEqual(relative(rows,[],10),.1+2*log(.999/1.001))
        self.assertEqual(relative(rows,[1],10),0)
        rows[1] = dict(symbol=None,gross=.1)
        self.assertAlmostEqual(relative(rows,[],10),.1+log(.999/1.001))
