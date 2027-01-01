from unittest import TestCase
from unittest.mock import patch
from finance_ai.noon_checks import digest, display, verify


class NoonTests(TestCase):
    def test_recompute_even_with_valid_digest(self):
        p = dict(days=['2026-12-16'],plan={},strategy={},bars={},result=dict(target='DBC'))
        with patch('finance_ai.noon_checks.forecast',return_value=dict(target='IEF')):
            with self.assertRaises(ValueError):
                verify(dict(payload=p,sha=digest(p)),{},{})

    def test_quotes_and_checksum(self):
        r = dict(entry='2026-12-17T09:36:00-05:00',original='SPY',target='SPY',benchmark='SPY',
                 first={'SPY':dict(ask=100)},last={'SPY':dict(bid=100)},returns={'SPY':0})
        p = dict(result=r)
        snapshot = dict(payload=p,sha=digest(p))
        self.assertEqual(display(snapshot)['target'],'SPY +0.000%')
        r['returns']['SPY'] = 1
        with self.assertRaises(ValueError):
            display(snapshot)
        with self.assertRaises(ValueError):
            display(dict(payload=p,sha=digest(p)))
