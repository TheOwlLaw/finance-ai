from unittest import TestCase
from finance_ai.session_components import components, selector
from finance_ai.strategy_experiment import simulate


class ComponentTests(TestCase):
    def setUp(self):
        self.days = ['2026-01-0'+str(i) for i in (5,6,7,8)]
        self.strategy = dict(symbols=['DBC','SPY'],lookback=2,kind='momentum',
                             rebalance_sessions=21,name='fixture')
        self.bars = {s:{d:dict(o=o,c=c) for d,(o,c) in zip(self.days,series)}
                     for s,series in [('DBC',[(100,100),(90,100),(90,110),(220,225)]),
                                      ('SPY',[(100,100),(110,100),(110,105),(50,49)])]}

    def test_components_recombine_and_ignore_future_bars(self):
        data = components(self.days,self.bars)
        prefix = components(self.days[:3],self.bars)
        for s in self.strategy['symbols']:
            for d in self.days[:3]:
                night = data['overnight/'+s][d]['c']
                regular = data['regular/'+s][d]['c']
                self.assertAlmostEqual(night*regular,self.bars[s][d]['c']/100)
                self.assertEqual(night,prefix['overnight/'+s][d]['c'])
                self.assertEqual(regular,prefix['regular/'+s][d]['c'])

    def test_fill_uses_real_open_and_signal_ignores_entry_gap(self):
        data = components(self.days,self.bars)
        for part,pick,opening in [('overnight','SPY',50),('regular','DBC',220)]:
            result = simulate(self.days,data,self.strategy,self.days[-1],self.days[-1],
                              'SPY',100,10,selector=selector(part))
            fill, = result['fills']
            self.assertEqual(fill['symbol'],pick)
            self.assertAlmostEqual(fill['price'],opening*1.001)
