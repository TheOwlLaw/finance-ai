from datetime import date, timedelta
from unittest import TestCase

from finance_ai.relative_leadership import passive, replay, screen


class LeadershipTests(TestCase):
    def setUp(self):
        self.days = [(date(2020,1,1)+timedelta(days=i)).isoformat() for i in range(90)]
        self.bars = {s:{d:dict(o=100,c=100) for d in self.days} for s in ('SPY','QQQ')}
        self.plan = dict(name='test',lookback=63,rebalance_sessions=21,cost_bps=10,symbols=['SPY','QQQ'])

    def test_tie_uses_spy_then_switch_at_next_open(self):
        days = self.days
        self.bars['QQQ'][days[64]]['c'] = 120
        self.bars['QQQ'][days[84]]['c'] = 110
        self.bars['SPY'][days[85]]['o'] = 105
        self.bars['QQQ'][days[85]]['o'] = 125
        self.bars['QQQ'][days[-1]]['c'] = 150
        row = replay(days,self.bars,self.plan,days[64],days[-1])
        self.assertEqual(row['fills'],4)
        self.assertAlmostEqual(row['qqq_share'],5/26)
        self.assertAlmostEqual(row['active']['net'],1.05*1.2*(.999/1.001)**2-1)
        self.assertAlmostEqual(row['gross_gap_spy'],.26)
        self.assertAlmostEqual(row['equal']['net'],1.25*.999/1.001-1)
        self.assertAlmostEqual(row['matched']['net'],(1+.5*5/26)*.999/1.001-1)

    def test_equal_mix_drifts_without_rebalancing(self):
        self.bars['QQQ'][self.days[10]]['c'] = 300
        result = passive(self.days,self.bars,.5,0)
        self.assertEqual(result,dict(net=0,drawdown=-.5))

    def test_no_switch_and_duplicate_starts(self):
        row = replay(self.days,self.bars,self.plan,self.days[64],self.days[-1])
        self.assertEqual(row['fills'],2)
        self.assertAlmostEqual(row['active']['net'],row['SPY']['net'])
        with self.assertRaises(ValueError):
            screen([row]*21)
