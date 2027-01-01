from unittest import TestCase
from finance_ai.retention_timing import accelerated, delayed, ramp


class TimingTests(TestCase):
    def test_delayed_purchase_survives_rebalance(self):
        days = list('abcd')
        bars = {s:{d:dict(o=p,c=p) for d,p in zip(days,prices)}
                for s,prices in [('SPY',[1,1,1,1]),('DBC',[1,2,4,8])]}
        picks = dict(a='DBC',b='SPY',c='DBC',d='SPY')
        result = delayed(days,bars,picks,2,1,0)
        self.assertAlmostEqual(result['net'],150)
        self.assertEqual(result['trades'],6)
        self.assertAlmostEqual(delayed(days,bars,picks,2,1,10)['net'],
                               100*(.5*.999/1.001*(1+4*.999/1.001)-1))

    def test_pending_at_end_is_unfilled(self):
        days = list('abc')
        bars = {'SPY':{d:dict(o=100,c=101) for d in days}}
        actual = delayed(days,bars,dict(a='SPY',b='SPY',c='DBC'),2,1,10)
        self.assertEqual(actual,ramp(days,bars,dict.fromkeys(days,'SPY'),2,10))

    def test_exit_uses_previous_close_only(self):
        bars = {s:{d:dict(c=100) for d in range(65)} for s in ('QQQ','SPY')}
        bars['QQQ'][63]['c'] = 99
        bars['QQQ'][64]['c'] = 110
        self.assertEqual(accelerated(list(range(65)),bars,{64:['QQQ','DBC']}),{64:['DBC']})
