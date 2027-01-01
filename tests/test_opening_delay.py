import unittest

from finance_ai.opening_quotes import relative_entry_delay


class OpeningDelayTests(unittest.TestCase):
    def setUp(self):
        self.legs = {s: dict(status=['ok'] * 6, observations=[[99, 100]] * 6)
                     for s in ('DBC', 'SPY')}

    def test_skip_failed_recheck_and_use_later_asks(self):
        self.legs['SPY']['status'][3] = 'spread'
        self.legs['DBC']['observations'][5] = [100, 101]
        result = relative_entry_delay(self.legs, (2, 5), lag=1)
        self.assertEqual(result['first_second'], 1)
        self.assertEqual(result['delays'][2], dict(second=5, change_bps=100))
        self.assertIsNone(result['delays'][5])

    def test_benchmark_and_missing_pairs(self):
        self.legs['SPY']['observations'][2] = [101, 102]
        result = relative_entry_delay(self.legs, (1,), lag=1)
        self.assertEqual(result['delays'][1]['change_bps'], -196.078)
        self.legs['DBC']['status'] = ['missing'] * 6
        self.assertEqual(relative_entry_delay(self.legs, (1,), lag=1),
                         dict(first_second=None, delays={1: None}))

    def test_misaligned(self):
        self.legs['DBC']['observations'].pop()
        with self.assertRaises(ValueError):
            relative_entry_delay(self.legs)
