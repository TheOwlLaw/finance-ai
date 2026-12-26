from unittest import TestCase
from finance_ai.leader_retention import carried, continuation, signals


class RetentionTests(TestCase):
    def test_independent_positions(self):
        days = list('abcd')
        entries = dict(zip(days,['DBC','SPY','QQQ','QQQ']))
        eligible = dict.fromkeys(days,['DBC','QQQ'])
        self.assertEqual(carried(days,entries,eligible,2),
                         dict(a='DBC',b='SPY',c='DBC',d='QQQ'))
        eligible['c'] = ['QQQ']
        self.assertEqual(carried(days,entries,eligible,2),entries)

    def test_prior_closes(self):
        days = list(range(129))
        bars = {s:{d:dict(c=100) for d in days} for s in ('SPY','DBC')}
        bars['DBC'][126]['c'] = 110
        bars['DBC'][127]['c'] = 80
        entries, eligible = signals(days,bars,dict(symbols=list(bars)))
        self.assertEqual(entries,{127:'DBC',128:'SPY'})
        self.assertEqual(eligible,{127:['DBC'],128:[]})

    def test_continued_drawdown_uses_preceding_close(self):
        row = continuation(list('abc'),dict(a=2,b=1,c=3),'b')
        self.assertEqual(row,dict(net=50,drawdown=-50))
