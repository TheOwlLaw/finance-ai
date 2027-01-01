from datetime import date, timedelta
from unittest import TestCase

from finance_ai.rotation_replay import challenger, compare, liquidated
from finance_ai.strategy_experiment import simulate


class RotationTests(TestCase):
    def setUp(self):
        self.days = [(date(2020, 1, 1)+timedelta(days=i)).isoformat() for i in range(170)]
        self.bars = {'SPY': {d: dict(o=100+i, c=101+i) for i,d in enumerate(self.days)}}
        self.strategy = dict(name='test',kind='momentum',lookback=126,rebalance_sessions=21,symbols=['SPY'])

    def test_staggered_entries_hold_without_repeated_costs(self):
        rows = compare(self.days,self.bars,self.strategy,self.days[127],self.days[-1])
        self.assertEqual([r['start'] for r in rows],self.days[127:148])
        for i,r in enumerate(rows):
            for key in ('momentum','challenger','spy'):
                self.assertAlmostEqual(r[key]['net'],270*.999/((227+i)*1.001)-1)
            self.assertEqual(r['challenger']['fills'],2)
        self.assertEqual(liquidated([dict(equity=100)],False,10)['net'],0)

    def test_same_day_crash_cannot_change_opening_order(self):
        first = self.days[127]
        self.bars['SPY'][first]['c'] = 1
        replay = simulate(self.days,self.bars,self.strategy,first,self.days[-1],'SPY',100,10,selector=challenger)
        self.assertEqual(replay['decisions'][0],dict(decision_session=self.days[126],fill_session=first,target='SPY'))
        self.assertAlmostEqual(replay['equity_curve'][1]['equity'],100/(227*1.001))
