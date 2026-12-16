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
