from unittest import TestCase
from finance_ai.unanimous_leader import select


class LeadershipTests(TestCase):
    def setUp(self):
        self.plan = dict(symbols=['SPY','DBC','QQQ'])
        self.history = {s:[100]*127 for s in self.plan['symbols']}
        self.history['DBC'][-1] = 110

    def test_all_horizons_required(self):
        self.assertEqual(select(self.history,self.plan),'DBC')
        for h in (21,63,126):
            self.history['QQQ'][-1-h] = 80
            self.assertEqual(select(self.history,self.plan),'SPY')
            self.history['QQQ'][-1-h] = 100

    def test_tie_and_negative(self):
        self.history['QQQ'][-1] = 110
        self.assertEqual(select(self.history,self.plan),'SPY')
        for symbol, last in zip(self.plan['symbols'],[80,99,90]):
            self.history[symbol][-1] = last
        self.assertEqual(select(self.history,self.plan),'SPY')

    def test_short_history(self):
        self.history['SPY'].pop()
        with self.assertRaises(ValueError):
            select(self.history,self.plan)
