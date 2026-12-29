from unittest import TestCase
from analysis.leader_rerank import rerank, decisions, compare


class RerankTests(TestCase):
    def test_same_days_removed_from_all_funds(self):
        prices = {"A":[1,2,4]+[8]*124,"B":[1,.9,.8]+[.7*1.001**i for i in range(124)]}
        self.assertEqual(rerank(prices),("B",[2,1,0]))
        self.assertEqual(rerank({"A":[1]*127,"B":[1]*127}),(None,[0,1,2]))
        prices["A"][50] = float("nan")
        with self.assertRaises(ValueError):
            rerank(prices)

    def test_next_open_excludes_current_close(self):
        days = list(range(128))
        bars = {s:{d:{"c":1+d*(.01 if s=="A" else .001)} for d in days} for s in ("A","SPY")}
        plan = dict(kind="momentum",lookback=126,rebalance_sessions=21,symbols=list(bars))
        before = dict(decisions(days,bars,plan))
        bars["SPY"][127]["c"] = 500
        after = dict(decisions(days,bars,plan))
        self.assertEqual(before[127],after[127])
        self.assertNotEqual(before[None][0],after[None][0])

    def test_cost_on_entry_and_exit_only_for_unchanged_holdings(self):
        days = list(range(63))
        bars = {s:{d:{"o":1,"c":1} for d in days} for s in ("A","SPY")}
        stats,wins = compare(days,bars,{d:(None,"A",[]) for d in days},10)
        self.assertEqual((stats[:2],wins),([-.2,0.],0))
