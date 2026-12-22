from unittest import TestCase

from analysis.momentum_neighbors import choices, replay, schedule


class NeighborTest(TestCase):
    def test_cash_disagreement_and_next_open(self):
        plan = dict(symbols=["DBC", "SPY"], kind="momentum", lookback=3, rebalance_sessions=1)
        days = list(range(6))
        bars = {s: {d: {"c": 100, "o": 100} for d in days} for s in plan["symbols"]}
        bars["DBC"][1]["c"] = 90
        bars["DBC"][5]["c"] = 200
        self.assertEqual(choices(days[:-1], bars, plan), (None, "DBC", None))
        rows = list(schedule(days, bars, plan))
        self.assertEqual(rows, [(5, "DBC", "SPY", None)])
        self.assertEqual(replay(rows, bars, 5, 0), (1, 2, 1, 1, 1))

    def test_no_repeat_cost_when_unchanged(self):
        bars = {"SPY": {1: {"o": 100}, 2: {"c": 100}}}
        rows = [(i, "SPY", "SPY", "SPY") for i in (1, 2)]
        for value in replay(rows, bars, 2, .001)[1:]:
            self.assertAlmostEqual(value, .999 / 1.001)
