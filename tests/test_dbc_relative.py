from unittest import TestCase

from analysis.dbc_relative import lagged, sensitivity


class RelativeTests(TestCase):
    def test_strictly_positive_and_behind(self):
        days = list(range(23))
        bars = {s: {i: {"c": 100} for i in days} for s in ("DBC", "SPY")}
        bars["SPY"][21]["c"] = 102
        bars["DBC"][22]["c"] = 200
        for value, expected in [(99, False), (100, False), (101, True), (102, False), (103, False)]:
            bars["DBC"][21]["c"] = value
            self.assertEqual(lagged(days, bars, 21), expected)
        with self.assertRaises(ValueError):
            lagged(days, bars, 20)

    def test_leave_one_out(self):
        sample = [(None, None, None, {"DBC": g, "SPY": 1}) for g in (1.1, .9, 1)]
        self.assertEqual(sensitivity(sample), (0, -4.99, 4.99))
        with self.assertRaises(ValueError):
            sensitivity(sample[:1])
