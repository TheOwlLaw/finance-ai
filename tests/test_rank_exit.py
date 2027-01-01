from unittest import TestCase
from analysis.rank_exit import schedules


class RankExit(TestCase):
    def test_reset_and_no_midblock_reentry(self):
        leaders = ["DBC","QQQ","DBC",None,"SPY","DBC","DBC","DBC","DBC","DBC","DBC","DBC"]
        picks = {i:(s,False) for i,s in enumerate(leaders)}
        base, early = schedules(list(picks), picks, hold=6)
        self.assertEqual(list(base), [0,6])
        self.assertEqual(early, {0:("DBC",False),4:("SPY",False),6:("DBC",False)})

    def test_cash_spy_and_block_boundary(self):
        leaders = [None,"DBC","DBC","SPY","DBC","DBC","DBC","DBC","SPY","DBC","SPY","DBC"]
        picks = {i:(s,False) for i,s in enumerate(leaders)}
        base, early = schedules(list(picks), picks, hold=3)
        self.assertEqual(early, base)
        with self.assertRaises(ValueError):
            schedules(list(picks)[:-1], picks, hold=3)
