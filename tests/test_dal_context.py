from unittest import TestCase
from analysis.dal_context import NAMES, cohorts, divergence, stats


class ContextTests(TestCase):
    def test_next_open_and_distinct_holdings(self):
        days = list(range(14))
        bars = {s:{d:{"o":100,"c":100} for d in days} for s in NAMES}
        for i in (3,8):
            bars["DAL"][i]["c"]=105
            bars["SPY"][i]["c"]=110
        bars["DAL"][4]["o"]=110
        rows = list(cohorts(days,bars))
        self.assertEqual([day for day,_ in rows],[3,8])
        self.assertAlmostEqual(rows[0][1]["DAL"],105/110-1)
        self.assertEqual(len(list(cohorts(days[:-1],bars))),1)

    def test_strict_benchmarks(self):
        self.assertFalse(divergence(dict(DAL=.1,JETS=.1,peers=0,SPY=.2)))
        self.assertFalse(divergence(dict(DAL=.1,JETS=0,peers=.15,SPY=.2)))

    def test_asymmetric_costs(self):
        rows = [("x",dict(DAL=.005,JETS=.002,SPY=0,peers=.01))]
        self.assertEqual(stats(rows,10)["both"],1)
        self.assertEqual(stats(rows,10)["all_three"],0)
        self.assertEqual(stats(rows,50)["both"],0)
