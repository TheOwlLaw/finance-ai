from unittest import TestCase
from analysis.relative_leader import select, schedule, replay


class RelativeTests(TestCase):
    rule = dict(symbols=["SPY","DBC"], lookback=3, rebalance_sessions=2, kind="momentum")

    def test_confirm_and_tie(self):
        for prices, target in [([100,110,112,114],"SPY"),([100,105,110,120],"DBC"),
                               ([100,95,100,108],"SPY"),([100,100,101,99],"SPY")]:
            self.assertEqual(select(dict(SPY=[100,100,103,108],DBC=prices), self.rule)[1],target)
        self.assertEqual(select(dict(SPY=[100,99,98,97],DBC=[100,91,92,95]),self.rule),(None,"SPY"))

    def test_prior_close_only(self):
        bars = {s:{i:dict(c=c) for i,c in enumerate(values)}
                for s,values in dict(SPY=[100,100,103,108,200],DBC=[100,105,110,120,1]).items()}
        self.assertEqual(list(schedule(list(range(5)),bars,self.rule)),[(4,("DBC","DBC"))])

    def test_buy_hold_identity(self):
        grid = list(range(12))
        bars = {"SPY":{d:dict(o=100+d,c=101+d) for d in grid}}
        rows = list(replay(grid,bars,{d:("SPY","SPY") for d in grid},2,30))
        self.assertEqual(len(rows),2)
        for r in rows:
            self.assertEqual((r["vs_spy"],r["vs_rotation"],r["drawdown_gap"],r["fills"]),(0,0,0,2))
