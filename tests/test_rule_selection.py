from unittest import TestCase
from analysis.rule_selection import select,replay,BLOCKS


class SelectionTests(TestCase):
    def setUp(self):
        self.days = list(range(BLOCKS+1))
        self.picks = {d:("DBC",False) for d in self.days}
        self.bars = {s:{d:dict(o=100,c=100) for d in self.days} for s in ("SPY","QQQ","DBC")}

    def test_ties_and_partial_history(self):
        self.assertEqual(select(self.days[:-1],self.bars,self.picks,1,10),"SPY")
        with self.assertRaises(ValueError):
            select(self.days[:-2],self.bars,self.picks,1,10)

    def test_selection_precedes_reversal(self):
        self.bars["QQQ"][BLOCKS-1]["c"] = 110
        self.bars["DBC"][BLOCKS-1]["c"] = 120
        self.bars["DBC"][BLOCKS]["c"] = 50
        r = replay(self.days,self.bars,self.picks,1,10)
        self.assertAlmostEqual(r["Momentum"],0)
        self.assertAlmostEqual(r["Pair"],-50)
        self.assertAlmostEqual(r["SPY"],-50)
