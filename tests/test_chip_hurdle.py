from unittest import TestCase
from analysis.chip_hurdle import block,evaluate


class HurdleTests(TestCase):
    def setUp(self):
        self.days = list(range(40))
        self.prices = {s:{d:dict(o=100,c=100) for d in self.days} for s in ("SOXX","SPY")}

    def test_cash_flows_and_ties(self):
        row = block(self.days,self.prices,20,10)
        self.assertAlmostEqual(row["hold"],9990/10010)
        self.assertAlmostEqual(row["overnight"],row["hold"])
        self.assertAlmostEqual(row["trend"],row["hold"]**20)
        self.assertEqual(row["trades"],2)
        self.assertIsNone(row["needed"])

    def test_signal_lags_and_switch_fee(self):
        self.prices["SOXX"][19]["c"] = 101
        self.prices["SOXX"][20]["c"] = 90
        self.prices["SOXX"][21]["o"] = 95
        row = block(self.days,self.prices,20,10)
        self.assertAlmostEqual(row["trend"],.9*row["control"])
        self.assertAlmostEqual(row["upper"],row["control"])
        self.assertAlmostEqual(row["overnight"],.95*row["hold"]**2)
        self.assertEqual(row["trades"],4)

    def test_excludes_short_sessions(self):
        cal = [dict(date=d,open="09:30",close="16:00") for d in self.days]
        cal[-1]["close"]="13:00"
        self.assertFalse(evaluate(self.days,self.prices,cal,10))
