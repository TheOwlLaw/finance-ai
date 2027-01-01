import unittest

from finance_ai.momentum_schedule import rankings
from finance_ai.strategy_experiment import simulate


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        self.days = [f'2025-01-{i:02d}' for i in range(1, 13)]
        self.strategy = dict(name='test', symbols=['SPY','X'], lookback=2, kind='momentum', rebalance_sessions=3)
        self.bars = {s:{d:dict(o=100,c=100) for d in self.days} for s in self.strategy['symbols']}
        self.bars['X'][self.days[4]]['c'] = 150

    def test_same_window_no_same_close(self):
        def run(offset):
            return simulate(self.days,self.bars,self.strategy,self.days[3],self.days[-1],'SPY',100,10,offset=offset)
        for i in range(3):
            book = run(i)
            self.assertEqual(book['sessions'],9)
            self.assertEqual(book['decisions'][0]['fill_session'],self.days[3])
            self.assertTrue(all(d['decision_session'] < d['fill_session'] for d in book['decisions']))
            self.assertEqual(book['benchmark_curve'],run(0)['benchmark_curve'])
        self.assertIsNone(run(1)['decisions'][1]['target'])
        self.assertEqual(run(2)['decisions'][1]['target'],'X')
        with self.assertRaises(ValueError):
            run(3)

    def test_rankings_cash_and_coverage(self):
        rows = list(rankings(self.days[:7],self.bars,self.strategy))
        self.assertEqual(rows[2]['target'],'X')
        self.assertEqual(rows[2]['lead'],.5)
        self.assertEqual(rows[-1]['target'],'Cash')
        with self.assertRaises(ValueError):
            list(rankings(self.days[:6],self.bars,self.strategy))
