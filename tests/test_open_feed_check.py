from unittest import TestCase
from finance_ai.open_feed_check import compare, SYMBOLS


class FeedChecks(TestCase):
    def setUp(self):
        t='2026-12-18T14:35:00Z'
        self.left = {s:dict(status=['ok'],observations=[[99,100,t]]) for s in SYMBOLS}
        self.right = {s:dict(ask=100,time=t) for s in SYMBOLS}

    def test_sign_and_units(self):
        self.left['SPY']['observations'][0][1]=100.05
        self.assertAlmostEqual(compare(self.left,self.right,10)['relative'],-5)
        self.left['DBC']['observations'][0][1]=100.05
        self.assertEqual(compare(self.left,self.right,10)['relative'],0)

    def test_unmeasured(self):
        self.right['SPY']['time']='2026-12-18T14:34:49Z'
        self.assertEqual(compare(self.left,self.right,10)['status'],'Unsynchronized')
        self.assertNotIn('relative',compare(self.left,None,10))
        self.left['SPY']['status']=['spread']
        self.assertEqual(compare(self.left,self.right,10)['status'],'IEX unavailable')
