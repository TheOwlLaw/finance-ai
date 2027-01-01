from math import exp
from unittest import TestCase
from analysis.rotation_years import contributions,simulate


class YearTests(TestCase):
    def test_cash_at_year_end(self):
        days = ["2024-12-31","2025-01-02"]
        bars = {"SPY":{d:dict(o=100,c=100) for d in days}}
        rows = contributions(days,bars,{days[0]:(None,False)},10)
        self.assertAlmostEqual(exp(rows["2024"]),1.001)
        self.assertAlmostEqual(exp(rows["2025"]),1/.999)

    def test_no_artificial_turnover(self):
        days = ["2023-12-29","2024-01-02","2025-01-02"]
        bars = {s:{d:dict(o=100,c=100) for d in days} for s in ("SPY","DBC")}
        bars["DBC"][days[0]]["c"] = 110
        bars["DBC"][days[1]]["c"] = 120
        orders = {days[0]:("DBC",False),days[2]:(None,False)}
        rows = contributions(days,bars,orders,10)
        self.assertAlmostEqual(exp(rows["2023"]),1.1)
        self.assertAlmostEqual(exp(rows["2024"]),120/110)
        books = simulate(days,bars,orders,10)
        self.assertAlmostEqual(exp(sum(rows.values())),(1+books["base"]["net"])/(1+books["spy"]["net"]))
