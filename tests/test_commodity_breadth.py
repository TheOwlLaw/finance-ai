import unittest
from analysis.commodity_breadth import ALL, panel, breadth, outcomes, contrast


class BreadthTest(unittest.TestCase):
    def setUp(self):
        self.days = [f"2026-01-{i:02d}" for i in range(1,29)]
        self.raw = {s:[dict(t=t,o=10,c=10) for t in self.days] for s in ALL}

    def test_ties_and_future_are_excluded(self):
        for s in ("DBA","DBB","USO"):
            self.raw[s][5]["c"] = 11
        self.raw["GLD"][6]["c"] = 20
        self.assertEqual(breadth(panel(self.raw),self.days,5),3)

    def test_next_open_and_round_trip_cost(self):
        self.raw["DBC"][5]["o"] = 20
        self.raw["DBC"][27]["o"] = 11
        rows = list(outcomes(panel(self.raw),self.days,self.days[0],self.days[-1]))
        self.assertEqual(len(rows),1)
        self.assertAlmostEqual(rows[0][2],100*(1.1*.999/1.001-1))

    def test_duplicate(self):
        self.raw["DBC"].append(self.raw["DBC"][-1])
        with self.assertRaises(ValueError):
            panel(self.raw)

    def test_year_removal(self):
        self.assertEqual(contrast([("2022",True,9),("2021",False,2),("2021",True,3)],"2022"),1)
