from unittest import TestCase
from finance_ai.volume_confirmation import balance, selector


class VolumeTests(TestCase):
    strategy = dict(symbols=['DBC'],kind='momentum',lookback=21)

    def test_large_down_day_changes_pick_and_ignores_start_volume(self):
        history = {'DBC':[90,100,110,105]+[105]*18,'volume/DBC':[99999,1,1,10]+[1]*18}
        self.assertAlmostEqual(balance(history,'DBC',True),-8/30)
        self.assertAlmostEqual(balance(history,'DBC',False),1/21)
        self.assertEqual(selector(True)(history,self.strategy),'SPY')
        self.assertEqual(selector(False)(history,self.strategy),'DBC')
        history['volume/DBC'][3] = 2
        self.assertEqual(selector(True)(history,self.strategy),'DBC')

    def test_cash_remains_cash_and_short_window_fails(self):
        history = {'DBC':[120]+[110]*21,'volume/DBC':[100]*21}
        self.assertIsNone(selector(True)(history,self.strategy))
        history['volume/DBC'].pop()
        with self.assertRaises(ValueError):
            balance(history,'DBC',True)
