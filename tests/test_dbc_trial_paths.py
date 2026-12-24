from unittest import TestCase

from analysis.dbc_trial_paths import paths, summary


class TrialPaths(TestCase):
    def setUp(self):
        self.days = list("abcdefghijklm")
        self.bars = {s:{d:dict(o=100,c=100) for d in self.days} for s in ("DBC","SPY")}
        self.picks = {d:("DBC", True) for d in self.days}
        self.plan = dict(strategy=dict(rebalance_sessions=2),evaluation_sessions=6,cost_bps_each_fill=0)

    def rows(self):
        return list(paths(self.days,self.bars,self.picks,self.plan))

    def test_disjoint_complete_windows(self):
        self.assertEqual([(r["entry"],r["end"]) for r in self.rows()], [("a","f"),("g","l")])
        self.picks["a"] = ("DBC", False)
        self.picks["b"] = ("QQQ", True)
        self.assertEqual([r["entry"] for r in self.rows()], ["c"])
        self.assertIsNone(summary(self.rows())["full_pp"]["without_best"])

    def test_switch_uses_next_open_and_keeps_future_decisions(self):
        self.bars["DBC"]["b"]["c"] = 110
        self.bars["DBC"]["c"]["o"] = 120
        self.bars["DBC"]["f"]["c"] = 144
        row = self.rows()[0]
        self.assertAlmostEqual(row["first_pp"],10)
        self.assertAlmostEqual(row["full_pp"],44)
        self.assertAlmostEqual(row["alternative_pp"],20)
        self.assertEqual(summary(self.rows())["full_pp"]["without_best"],0)

    def test_only_charge_when_switching(self):
        self.plan["cost_bps_each_fill"] = 10
        row = self.rows()[0]
        self.assertEqual(row["full_pp"],0)
        factor = .999/1.001
        self.assertAlmostEqual(row["alternative_pp"],100*(factor**2-factor))
