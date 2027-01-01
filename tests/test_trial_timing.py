from unittest import TestCase
from analysis.trial_timing import alternatives,contrast


class TimingTests(TestCase):
    def test_only_repeated_picks_move(self):
        self.assertEqual(list(alternatives(("DBC","DBC",None),("SPY","DBC",None))),
                         [("DBC","SPY",None)])
        self.assertEqual(list(alternatives(("SPY","DBC","QQQ"),("SPY","DBC","SPY"))),[])
        self.assertEqual(len(list(alternatives(("DBC",)*3,("SPY","SPY","DBC")))),2)

    def test_trade_match_and_return(self):
        grid = list(range(63))
        bars = {s:{i:dict(o=100,c=100) for i in grid} for s in ("SPY","DBC")}
        bars["DBC"][21]["o"] = 110
        a,b = contrast(grid,bars,("DBC",)*3,("DBC","SPY","SPY"),0)
        self.assertAlmostEqual(b,10)
        self.assertGreater(a,b)
        self.assertIsNone(contrast(grid,bars,("DBC",)*3,("SPY","DBC","SPY"),0)[1])
