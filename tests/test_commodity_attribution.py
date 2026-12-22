from unittest import TestCase
from analysis.commodity_attribution import attribute, curve, drawdown


class AttributionTests(TestCase):
    def test_overnight_belongs_to_new_year_and_old_asset(self):
        days = ["2021-12-31", "2022-01-03"]
        bars = {"SPY": {days[0]: {"o": 100, "c": 110}, days[1]: {"o": 99}},
                "DBC": {days[1]: {"o": 50, "c": 55}}}
        marks = curve(days, bars, dict(zip(days, bars)), 0)
        factors = attribute(days, marks)
        self.assertAlmostEqual(factors["2021"], 1.1)
        self.assertAlmostEqual(factors["2022"], .99)
        self.assertAlmostEqual(drawdown(marks), -.01)

    def test_costs_and_initial_capital(self):
        bars = {"SPY": {1: {"o": 100, "c": 80}, 2: {"c": 100}}}
        marks = curve([1, 2], bars, {1: "SPY", 2: "SPY"}, .001)
        self.assertAlmostEqual(marks[-1], .999 / 1.001)
        self.assertAlmostEqual(drawdown(marks), .8 / 1.001 - 1)
