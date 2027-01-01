from unittest import TestCase

from analysis.leader_lag import calls, compare, episodes, signal


class LagTest(TestCase):
    def test_prior_closes_only(self):
        rule = dict(kind="momentum", symbols=["SPY","DBC"], lookback=3, rebalance_sessions=2)
        series = dict(SPY=[100,100,103,108,200], DBC=[100,110,112,114,1])
        bars = {s: {i: dict(c=c) for i,c in enumerate(values)} for s,values in series.items()}
        self.assertEqual(list(calls(list(range(5)), bars, rule)), [(4,("DBC",True))])
        self.assertEqual(signal(dict(SPY=[100,100,101,103],DBC=[100,110,111,110]),rule),("DBC",False))
        self.assertEqual(signal(dict(SPY=[100,100,101,99],DBC=[100,110,111,97]),rule),(None,False))

    def test_nonoverlapping_complete_windows_and_exclusion(self):
        grid = list(range(5))
        picks = {d: ("DBC",True) for d in grid}
        bars = {s:{d:dict(o=100,c=110 if s=="DBC" else 100) for d in grid} for s in ["SPY","DBC"]}
        report = episodes(grid,bars,picks,2,0)
        self.assertEqual(report,dict(n=2,leader_wins=2,mean_pp=10,median_pp=10))
        self.assertEqual(compare(grid,bars,picks,2,10,True)["switches"],0)
        self.assertEqual(compare(grid,bars,picks,2,10,False)["worse"],2)
