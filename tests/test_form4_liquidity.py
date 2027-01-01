from unittest import TestCase
from finance_ai.form4_liquidity import simulate


class FeasibilityTests(TestCase):
    def setUp(self):
        self.assets = {s:dict(tradable=True,fractionable=s!='A') for s in ('A','B','C','D','SPY')}
        self.q = {s:dict(time='2026-12-18T14:34:59Z',bid=9.99,ask=10) for s in self.assets}

    def test_no_redistribution(self):
        self.q['C'] = dict(error='missing')
        self.q['D']['bid'] = 8
        report = simulate(self.assets,self.q,self.q)
        self.assertEqual(report['positions'],{'A':2,'B':2.5})
        self.assertAlmostEqual(report['cash'],55)
        self.assertAlmostEqual(report['value'],99.955)
        self.assertAlmostEqual(report['benchmark'],99.9)

    def test_missing_exit(self):
        result = simulate(self.assets,self.q,dict(self.q,A=dict(error='missing')))
        self.assertNotIn('value',result)
        self.assertIn('A',result['positions'])

    def test_all_cash(self):
        for s in ('A','B','C','D'):
            self.q[s]['time']='2026-12-18T14:34:51Z'
        result = simulate(self.assets,self.q,self.q)
        self.assertEqual(result['status'],'All cash')
        self.assertEqual(result['value'],100)
        self.q['SPY']=dict(error='missing')
        self.assertNotIn('value',simulate(self.assets,self.q,self.q))
