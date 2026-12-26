from unittest import TestCase
from finance_ai.signal_overlap import association, majority, review


class OverlapTests(TestCase):
    def test_distinct_votes(self):
        plan = dict(kind='momentum',lookback=21,symbols=['DBC'])
        history = {'DBC':[90,100,110,105]+[105]*18,'volume/DBC':[1,1,1,10]+[1]*18,
                   'UUP':[100]*22}
        self.assertEqual(majority(history,plan),'DBC')
        history['UUP'][-1]=101
        self.assertEqual(majority(history,plan),'SPY')
        history['DBC'][0]=120
        self.assertIsNone(majority(history,plan))

    def test_overlap_and_nonoverlap(self):
        rows = [dict(index=i,signal=str(i),gap_pp=g,rising=True,down_days=True,down_volume=v)
                for i,g,v in [(1,1,True),(2,100,True),(22,-2,False)]]
        result = review(rows)
        self.assertEqual(result['all_three']['dates'],['1'])
        self.assertEqual(result['majority']['dates'],['1','22'])
        self.assertEqual(result['majority']['median_pp'],-.5)
        self.assertEqual(result['pairs']['down_days/down_volume']['overlap'],.667)
        self.assertIsNone(association([], 'a','b')['overlap'])

    def test_dollar_controls(self):
        from finance_ai.dollar_vote import paired
        plan = dict(kind='momentum', lookback=21, symbols=['DBC'])
        history = {'DBC':[90,100,110,105]+[105]*18,'volume/DBC':[1,1,1,10]+[1]*18}
        self.assertEqual(majority(history, plan, dollar=False), 'DBC')
        self.assertEqual(majority(history, plan, dollar=True), 'SPY')
        row = dict(start='a', end='b', spy={}, momentum={}, challenger=dict(net=.1))
        self.assertEqual(paired([row], [dict(row, challenger=dict(net=.08))]),
                         dict(wins=1, median_pp=2))
        with self.assertRaises(ValueError):
            paired([row], [dict(row, start='c')])
