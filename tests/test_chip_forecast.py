import unittest

from finance_ai.chip_forecast import forecast
from finance_ai.chip_leadership import FUNDS


class ForecastTest(unittest.TestCase):
    def setUp(self):
        self.days = list(range(1000))
        self.prices = {s:{d:dict(o=100.,c=100.) for d in self.days} for s in FUNDS}

    def test_final_training_open_and_flat_features(self):
        self.prices['QQQ'][900]['o'] = 110.
        result = forecast(self.days,self.prices,900)
        self.assertAlmostEqual(result['prediction'],.1/result['n'])
        self.assertEqual(result['pick'],'QQQ')
        self.assertEqual(forecast(self.days,self.prices,900,1)['prediction'],0)
        for j in range(901,1000):
            self.prices['QQQ'][j] = dict(o=1.,c=999.)
        self.assertEqual(forecast(self.days,self.prices,900),result)

    def test_incomplete_history_and_future_lag(self):
        for i,lag in [(100,0),(900,-1),(900,21)]:
            with self.assertRaises(ValueError):
                forecast(self.days,self.prices,i,lag)
