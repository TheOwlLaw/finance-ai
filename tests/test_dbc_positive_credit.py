from unittest import TestCase
from unittest.mock import patch
from analysis.dbc_positive_credit import episodes


class PositiveCredit(TestCase):
    def test_entry_day_credit_and_future_returns_do_not_select_entry(self):
        days = [f"d{i:03}" for i in range(148)]
        bars = {s:{d:dict(o=100,c=100) for d in days} for s in ("HYG","IEI","SPY","DBC")}
        bars["SPY"][days[126]]["c"] = 101
        bars["DBC"][days[126]]["c"] = 99
        bars["HYG"][days[127]]["c"] = 80
        bars["DBC"][days[-1]]["c"] = 110
        def collect():
            with patch("analysis.dbc_positive_credit.calls",return_value=[(days[127],("DBC",True))]):
                return list(episodes(days,bars,dict(rebalance_sessions=21),"d000"))
        row, = collect()
        self.assertTrue(row["credit"])
        self.assertTrue(row["setup"])
        self.assertAlmostEqual(row["gap"],10*.999/1.001)
        bars["HYG"][days[126]]["c"] = 99
        self.assertFalse(collect()[0]["credit"])
        bars["SPY"][days[126]]["c"] = 100
        self.assertEqual(collect(),[])
