from unittest import TestCase
from analysis.joint_decline import decide, signals, episodes, evaluate


class JointTests(TestCase):
    rule = dict(symbols=["DBC","SPY","IEF","GLD"],kind="momentum",lookback=3,rebalance_sessions=2)

    def setUp(self):
        self.history = dict(DBC=[100,101,103,105],SPY=[100,102,102,101],
                            IEF=[100,102,100,99],GLD=[100,101,102,103])

    def test_joint_strict_and_positive_leader(self):
        h = self.history
        self.assertEqual(decide(h,self.rule),("DBC","DBC"))
        h["IEF"][-1] = 102
        self.assertEqual(decide(h,self.rule),("DBC","SPY"))
        for s in h:
            h[s][-1] = 90
        self.assertEqual(decide(h,self.rule),("SPY","SPY"))

    def test_ignore_entry_day_close(self):
        bars = {s:{i:dict(c=c) for i,c in enumerate(series+[999])}
                for s,series in self.history.items()}
        self.assertEqual(list(signals(list(range(5)),bars,self.rule)),[(4,("DBC","DBC"))])

    def test_only_full_disjoint_windows(self):
        grid = list(range(5))
        bars = {s:{d:dict(o=100,c=110 if s=="DBC" else 100) for d in grid}
                for s in ("SPY","DBC")}
        calls = {d:("DBC","SPY") for d in grid}
        groups = episodes(grid,bars,calls,2,10)
        self.assertEqual([r[0] for r in groups["other"]],[0,2])
        self.assertAlmostEqual(groups["other"][0][2],10*9990/10010)
        self.assertEqual(evaluate(grid,bars,calls,2,10)["ties"],2)
