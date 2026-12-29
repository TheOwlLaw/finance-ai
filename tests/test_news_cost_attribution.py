from unittest import TestCase
from analysis.news_cost_attribution import evaluate


class CostAttribution(TestCase):
    def test_daily_weight_and_same_day_random_selection(self):
        points = [("a",.21,3,2,1),("a",-.3,1,0,-1),("b",.20,4,3,2)]
        lead = evaluate(points,1)
        self.assertEqual(lead["gross"],.75)
        self.assertEqual(lead["cross"],.5)
        self.assertEqual(lead["net"],.25)
        self.assertEqual(lead["selection"],.25)
        self.assertEqual(lead["mixed"],1)
        self.assertEqual(evaluate(points,-1)["net"],-.25)

    def test_single_stock_has_no_selection_control(self):
        self.assertIsNone(evaluate([("a",.3,2,1,0)],1)["selection"])
        self.assertIsNone(evaluate([],1))
