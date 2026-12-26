import unittest
from analysis.early_cycles import convert, trend


class EarlyHistory(unittest.TestCase):
    def test_adjusted_open_and_missing_date(self):
        row = dict(meta=dict(symbol="DBC", currency="USD"), timestamp=[1167667200],
                   indicators=dict(quote=[dict(open=[20], close=[25])], adjclose=[dict(adjclose=[10])]))
        self.assertEqual(convert("DBC", row, ["2007-01-01"])["2007-01-01"]["o"], 8)
        with self.assertRaises(ValueError):
            convert("DBC", row, ["2007-01-02"])

    def test_prior_close_only(self):
        days = list(range(202))
        bars = {"SPY": {d: {"c": 100} for d in days}}
        bars["SPY"][199]["c"] = 101
        bars["SPY"][200]["c"] = 1
        entries = {d: ("DBC", False) for d in days}
        self.assertEqual(trend(days, bars, entries), {200: ("SPY", False), 201: ("DBC", False)})
