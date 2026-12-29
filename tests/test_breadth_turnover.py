import unittest
from analysis.breadth_turnover import held, blocks, omit_year


class Turnover(unittest.TestCase):
    def series(self,symbols):
        return [(dict(rotation=s,filtered=s,benchmark="SPY"),dict(SPY=1,DBC=1.1)) for s in symbols]

    def test_no_churn(self):
        result = held(self.series(["DBC"]*3),10)
        self.assertEqual(result["filtered"][1],2)
        self.assertAlmostEqual(result["filtered"][0],100*(1.1**3*.999/1.001-1))

    def test_exit_and_resume(self):
        for middle in (None,"CASH","SPY"):
            result = held(self.series(["DBC",middle,"DBC"]),30)
            self.assertEqual(result["rotation"][1],6 if middle=="SPY" else 4)
            self.assertEqual(result["benchmark"][1],2)

    def test_idle(self):
        self.assertEqual(held(self.series([None]*3),30)["filtered"],(0,0))

    def test_year_costs_retained(self):
        rows = [("2024-12","2025-01",p,g) for p,g in self.series(["DBC"]*21)]
        self.assertEqual(omit_year(rows,"2025",30)[1],0)
        self.assertGreater(omit_year(rows,"2026",30)[1],0)

    def test_discontinuous(self):
        rows = [("x","y",p,g) for p,g in self.series(["DBC"]*43)]
        with self.assertRaises(ValueError):
            list(blocks(rows))
