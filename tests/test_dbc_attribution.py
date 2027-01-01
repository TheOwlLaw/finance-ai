from unittest import TestCase
from analysis.dbc_attribution import split


class Attribution(TestCase):
    def test_gap_before_entry_is_excluded_and_holding_parts_add(self):
        bars = {"DBC":{"a":dict(c=50),"b":dict(o=100,c=120),"c":dict(o=110,c=115)},
                "SPY":{"a":dict(c=200),"b":dict(o=200,c=210),"c":dict(o=220,c=230)}}
        result = split(["a","b","c"],bars)
        self.assertAlmostEqual(result["before"],100)
        self.assertAlmostEqual(result["overnight"],-15)
        self.assertAlmostEqual(result["intraday"],15)
        self.assertAlmostEqual(result["held"],result["overnight"]+result["intraday"])
        self.assertEqual(split(["a","b"],bars)["overnight"],0)

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            split(["a","a"],{})
        with self.assertRaises(ValueError):
            split(["a","b"],{"DBC":{"a":dict(c=100),"b":dict(o=float("nan"))}})
