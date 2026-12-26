from unittest import TestCase
from analysis.momentum_paths import project, replay


class Paths(TestCase):
    def setUp(self):
        self.strategy = dict(symbols=["SPY","DBC"], lookback=3, rebalance_sessions=2, kind="momentum")
        self.current = dict(SPY=[100,100,100,101], DBC=[80,90,110,105])

    def test_anchor_rolls_without_future_prices(self):
        prior = dict(SPY=[100,100,100], DBC=[50,50,50])
        self.assertEqual(project(self.current, prior, self.strategy), ["DBC","SPY"])
        prior["DBC"][-1] = 60
        self.assertEqual(project(self.current, prior, self.strategy), ["DBC","DBC"])
        self.assertEqual(len(self.current["DBC"]), 4)

    def test_nonoverlapping_returns_and_invalid_inputs(self):
        days = [f"2020-01-0{i}" for i in range(1,6)]
        prices = {s:{d:dict(c=100) for d in days} for s in self.strategy["symbols"]}
        self.assertEqual(len(list(replay(self.current, days, prices, self.strategy, 0))), 2)
        prices["SPY"][days[3]]["c"] = float("nan")
        with self.assertRaises(ValueError):
            list(replay(self.current, days, prices, self.strategy, 0))
