from unittest import TestCase

from finance_ai.dollar_filter import EXPOSED, filtered, unconditional


class DollarFilterTests(TestCase):
    def test_rising_only_and_exactly_21_sessions(self):
        for symbol in EXPOSED:
            strategy = dict(kind='momentum', symbols=[symbol], lookback=21)
            history = {symbol:[100]*21+[110], 'UUP':[100]+[120]*20+[101]}
            self.assertEqual(filtered(history,strategy),'SPY')
            for end in (100,99):
                history['UUP'][-1] = end
                self.assertEqual(filtered(history,strategy),symbol)
                self.assertEqual(unconditional(history,strategy),'SPY')

    def test_leaves_bonds_and_cash_unchanged(self):
        strategy = dict(kind='momentum', symbols=['IEF'], lookback=21)
        history = {'IEF':[100]*21+[101], 'UUP':[100]*21+[120]}
        self.assertEqual(filtered(history,strategy),'IEF')
        history['IEF'][-1] = 99
        self.assertIsNone(filtered(history,strategy))
