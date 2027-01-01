import unittest
from analysis.paired_closes import compare, parse_timestamp


class CloseChecks(unittest.TestCase):
    def test_position_and_quote_checks(self):
        at = parse_timestamp("2026-12-31T20:59:55Z")
        q = dict(bp=99.99,ap=100.01,bs=10,t="2026-12-31T20:59:54Z")
        q["as"] = 2
        raw = {"DBC":q,"SPY":dict(q)}
        books = {"strategy":dict(cash=1,positions={"DBC":1}),
                 "control":dict(cash=0,positions={"SPY":1})}
        self.assertEqual(compare(books,100,raw,at)["Gap (pp)"],1)
        raw["DBC"]["t"]="2026-12-30T20:59:54Z"
        with self.assertRaises(ValueError):
            compare(books,100,raw,at)
        raw["DBC"] = raw["SPY"]
        books["strategy"]["positions"]["GLD"]=1
        with self.assertRaises(ValueError):
            compare(books,100,raw,at)
