import unittest

from finance_ai.staggered_momentum import book, leaders


class StaggeredTests(unittest.TestCase):
    def test_oldest_allocation_moves_first_and_pays_both_costs(self):
        days = list('abcd')
        bars = {'A':{'c':dict(o=10,c=12),'d':dict(o=14,c=20)},
                'B':{'c':dict(o=5,c=5),'d':dict(o=5,c=6)}}
        # At c half owns A, half cash. At d the older A allocation moves to B.
        targets = {1:'A',2:None,3:'B'}
        ret, dd = book(days,bars,targets,2,4,2,10)
        a = .5 / (10*1.001)
        b = a*14*.999 / (5*1.001)
        self.assertAlmostEqual(ret,.5+b*6-1)
        self.assertEqual(dd,0)

    def test_constant_target_pays_only_one_purchase(self):
        days = list('abcdef')
        bars = {'A':{d:dict(o=10,c=10) for d in days}}
        ret, dd = book(days,bars,dict.fromkeys(range(6),'A'),2,6,3,20)
        self.assertAlmostEqual(ret,1/1.002-1)
        self.assertAlmostEqual(dd,ret)

    def test_signal_before_open_does_not_see_same_day_close(self):
        days = list('abcde')
        bars = {'A':{d:dict(c=10 if d!='d' else 20) for d in days}}
        rule = dict(kind='momentum',symbols=['A'],lookback=2)
        self.assertEqual(leaders(days,bars,rule), {3:None,4:'A'})
