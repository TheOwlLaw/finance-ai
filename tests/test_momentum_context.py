from unittest import TestCase
from finance_ai.momentum_context import explain


class MomentumContextTests(TestCase):
    def test_compounding_and_rolloff(self):
        strategy = dict(kind='momentum',symbols=['A','B'],lookback=126)
        series = [100, 109]+[120]*124+[108]
        result = explain({'A':series,'B':[100]*127,'USO':[100]*126+[200]},strategy)
        self.assertEqual(result['positive'],1)
        self.assertEqual(result['original'],'A')
        self.assertEqual(result['first_change'],1)
        self.assertIsNone(result['flat'][0])
        a = result['rows']['A']
        self.assertAlmostEqual(a['earlier'],.2)
        self.assertAlmostEqual(a['recent'],-.1)
        self.assertAlmostEqual((1+a['earlier'])*(1+a['recent'])-1,a['full'])
        self.assertEqual(len(series),127)

    def test_unchanged_cash_and_missing_history(self):
        strategy = dict(kind='momentum',symbols=['A'],lookback=126)
        self.assertIsNone(explain({'A':[100]*127},strategy)['first_change'])
        with self.assertRaises(ValueError):
            explain({'A':[100]*126},strategy)

    def test_same_session_removed_from_every_fund(self):
        from finance_ai.momentum_context import sensitivity
        plan = dict(kind='momentum',symbols=['A','B'],lookback=2)
        self.assertEqual(sensitivity({'A':[100,120,120],'B':[100,100,110]},plan),
                         [dict(offset=-2,alternative='B')])
        self.assertEqual(sensitivity({'A':[100,100,120],'B':[100,100,110]},plan),
                         [dict(offset=-1,alternative=None)])

    def test_filter_executes_next_open_and_carries_without_rebuying(self):
        from finance_ai.momentum_sensitivity import replay
        plan = dict(kind='momentum',symbols=['A','SPY'],lookback=126)
        days = list(range(150))
        prices = {'A':{i:dict(o=200,c=100 if i<126 else 200) for i in days},
                  'SPY':{i:dict(o=100,c=100 if i<149 else 110) for i in days}}
        result = replay(days,prices,plan,0,10)
        self.assertEqual(result['fragile'],2)
        self.assertAlmostEqual(result['original'],.999/1.001-1)
        self.assertAlmostEqual(result['filtered'],1.1*.999/1.001-1)
        self.assertEqual(result['spy'],result['filtered'])
