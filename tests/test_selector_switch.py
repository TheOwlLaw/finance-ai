from unittest import TestCase

from analysis.selector_switch import switch, spread


class SwitchTests(TestCase):
    def setUp(self):
        self.grid = list(range(25))
        self.bars = {s:{i:{"c":100} for i in self.grid} for s in ("SPY","QQQ")}
        self.raw = {22:("QQQ",False),23:("DBC",False),24:(None,False)}
        self.indices = dict(enumerate(self.grid))

    def test_last_closed_session_only(self):
        self.bars["QQQ"][21]["c"] = 90
        self.bars["QQQ"][22]["c"] = 500
        expected = dict(self.raw)
        expected[22] = ("SPY",False)
        self.assertEqual(switch(self.grid,self.bars,self.raw,self.indices),expected)
        self.assertEqual(switch(self.grid,self.bars,self.raw,self.indices,True),self.raw)
        self.assertEqual(self.raw[22][0],"QQQ")

    def test_ties_and_lead(self):
        for lead in (False,True):
            self.assertEqual(switch(self.grid,self.bars,self.raw,self.indices,lead),self.raw)
        self.bars["SPY"][21]["c"] = 95
        self.assertAlmostEqual(spread(self.grid[:22],self.bars),5)
        self.assertEqual(switch(self.grid,self.bars,self.raw,self.indices,True)[22][0],"SPY")
        with self.assertRaises(ValueError):
            spread(self.grid[:21],self.bars)
