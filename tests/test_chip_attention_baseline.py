from unittest import TestCase
from analysis.chip_attention_baseline import features, replay


class BaselineTests(TestCase):
    def test_ties_short_sessions_and_future_information(self):
        calendar = [dict(date=f"{i:04}",open="09:30",close="16:00") for i in range(275)]
        calendar[20]["close"] = "13:00"
        prices = [1.]*275
        prices[273] = 10
        rows,prior = replay(prices,calendar)
        self.assertEqual(len(prior),254)
        self.assertEqual(rows[0],("0273",True,1/254,1/254))
        self.assertEqual(rows[1][2],2/255)
        prices[273] = 1
        changed,_ = replay(prices,calendar)
        self.assertEqual(changed[0][2:],rows[0][2:])
        self.assertNotEqual(changed[1][2],rows[1][2])

    def test_state_and_calendar(self):
        self.assertEqual(features([1]*15+[2]*5),(1,True))
        self.assertEqual(features([1]*20),(1,False))
        with self.assertRaises(ValueError):
            replay([1,2],[dict(date="d")]*2)
