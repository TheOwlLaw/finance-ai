from math import log
from unittest import TestCase
from finance_ai.momentum_basket import allocate, basket


class BasketTests(TestCase):
    def test_costs_only_on_net_trades(self):
        cash,targets = allocate(0.,{'A':60,'B':40},['A','C'],3,.001)
        self.assertAlmostEqual(cash,targets['A'])
        self.assertAlmostEqual(cash,targets['C'])
        self.assertAlmostEqual(cash+sum(targets.values()),99.90)
        self.assertAlmostEqual(allocate(0.,{'B':100},[],3,.001)[0],99.90)
        self.assertAlmostEqual(allocate(0.,{'A':100},['A'],1,.001)[1]['A'],100)
        with self.assertRaises(ValueError):
            allocate(1,{},['A','A'],3,.001)

    def test_one_positive_and_two_cash_slots(self):
        plan = dict(symbols=['A','B'],lookback=2,rebalance_sessions=1)
        bars = {'A':[dict(o=10,c=c) for c in (8,9,10,11,12)],
                'B':[dict(o=10,c=c) for c in (10,10,10,10,100)],
                'SPY':[dict(o=10,c=10)]*5}
        result = basket(list(range(5)),bars,plan,3,4,0,3)
        self.assertAlmostEqual(result['net'],.2/3)
        self.assertAlmostEqual(result['best'],log(1+.2/3))
        self.assertEqual(result['drawdown'],0)

    def test_merge_consecutive_wins(self):
        plan = dict(symbols=['A'],lookback=2,rebalance_sessions=1)
        bars = {'A':[dict(o=v,c=v) for v in (7,8,9,10,11,12)],
                'SPY':[dict(o=10,c=10)]*6}
        result = basket(list(range(6)),bars,plan,3,5,10,1)
        self.assertAlmostEqual(result['net'],1.2*.999/1.001-1)
        self.assertAlmostEqual(result['best'],log(1.2))
