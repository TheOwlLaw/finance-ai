from unittest import TestCase
from analysis.selector_departures import excursions, attribute


class Departures(TestCase):
    def test_switches_and_cash_count_as_one_stretch(self):
        self.assertEqual(list(excursions(["SPY",None,"QQQ","QQQ","DBC","GLD"])),[(0,2),(4,6)])

    def test_counterfactual_includes_switch_cost(self):
        days = list(range(5))
        bars = {s:{d:dict(o=100,c=100) for d in days} for s in ("QQQ","SPY")}
        row = attribute(days,bars,["QQQ","SPY","QQQ","SPY","QQQ"],1,10)
        self.assertEqual(row["wins"],0)
        self.assertAlmostEqual(row["gap"],100*((.999/1.001)**4-1))
        self.assertAlmostEqual(row["omit"],100*((.999/1.001)**2-1))
        self.assertEqual(attribute(days,bars,["QQQ"]*5,1,10)["runs"],0)

    def test_cash_boundary_reconciles(self):
        days = list(range(3))
        bars = {"QQQ":{d:dict(o=100,c=100) for d in days}}
        row = attribute(days,bars,[None,"QQQ",None],1,10)
        self.assertAlmostEqual(row["gap"],0)
