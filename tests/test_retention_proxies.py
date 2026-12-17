from unittest import TestCase
from finance_ai.retention_proxies import similarity, PROXIES


class ProxyTests(TestCase):
    def test_daily_returns_and_direction(self):
        def series(values):
            return {i:dict(c=v) for i,v in enumerate(values)}
        a = series([100,110,99])
        self.assertEqual(similarity(range(3),a,series([200,220,198])),
                         dict(correlation=1,direction=1))
        self.assertEqual(similarity(range(3),a,series([100,90,99])),
                         dict(correlation=-1,direction=0))

    def test_universe(self):
        self.assertEqual(len(set(PROXIES.values())),7)
        self.assertFalse(set(PROXIES.values()) & (set(PROXIES)|{'SPY'}))
