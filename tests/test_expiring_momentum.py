import unittest

from finance_ai.expiring_momentum import expiring, evaluate
from finance_ai.momentum_context import hurdles
from finance_ai.strategy_experiment import choose_target


class ExpiryTests(unittest.TestCase):
    strategy = dict(kind='momentum', symbols=['A','SPY'], lookback=126, rebalance_sessions=21)

    def test_threshold(self):
        history = {'A':[90]*21+[110]*105+[100], 'SPY':[100]*127}
        self.assertEqual(expiring(history, self.strategy), 'A')
        self.assertAlmostEqual(hurdles(history, self.strategy)['A'], .1)
        for close, expected in [(110,None),(110.01,'A')]:
            path = {s:v+[100]*21 for s,v in history.items()}
            path['A'][-1] = close
            self.assertEqual(choose_target(path,self.strategy),expected)
        history['SPY'][-1] = 101
        self.assertIsNone(expiring(history, self.strategy))

    def test_no_overlapping_or_partial_outcomes(self):
        days = [str(20170000+i) for i in range(150)]
        bars = {s:{d:dict(o=100,c=90 if s=='A' and i<21 else 100)
                   for i,d in enumerate(days)} for s in self.strategy['symbols']}
        result = evaluate(days,bars,self.strategy)
        self.assertEqual(result['matches'],21)
        self.assertEqual(len(result['completed']),1)
        self.assertEqual(result['completed'][0]['entry'],days[127])
        self.assertEqual(result['completed'][0]['exit'],days[147])
        self.assertEqual(evaluate(days[:147],bars,self.strategy)['pending'],[days[126]])
