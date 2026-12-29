from unittest import TestCase
from analysis.projected_leader import picks, episodes
from finance_ai.strategy_experiment import choose_target


class ProjectedLeaderTests(TestCase):
    def test_matches_forward_flat_closes_without_entry_price(self):
        strategy = dict(symbols=["DBC","QQQ"], lookback=4, rebalance_sessions=2, kind="momentum")
        history = {"DBC":[90,110,130,125,120], "QQQ":[100,90,90,100,110]}
        bars = {s:{i:dict(c=v) for i,v in enumerate(series)} for s,series in history.items()}
        projected = choose_target({s:x+[x[-1]]*2 for s,x in history.items()},strategy)
        self.assertEqual(projected, "QQQ")
        self.assertEqual(list(picks(list(range(6)),bars,strategy)), [(5,("DBC",projected))])

    def test_first_eligible_and_complete_windows(self):
        grid = list(range(5))
        decisions = {i:("DBC","QQQ") for i in grid}
        bars = {s:{i:dict(o=100,c=price) for i in grid}
                for s,price in (("DBC",95),("QQQ",105),("SPY",100))}
        rows = list(episodes(grid,bars,decisions,2))
        self.assertEqual([r[0] for r in rows],[0,2])
        self.assertAlmostEqual(rows[0][1],10*9990/10010)
        self.assertAlmostEqual(rows[0][2],5*9990/10010)
