from unittest import TestCase
from analysis.selector_support import cases,category,disjoint


class SupportTests(TestCase):
    def test_current_and_majority(self):
        self.assertEqual(category(["QQQ"]*9+["SPY"]*7+["Momentum"]*5),"split")
        self.assertEqual(category(["QQQ"]*11+["SPY"]*10),"majority")
        self.assertIsNone(category(["SPY"]*11+["QQQ"]*10))
        with self.assertRaises(ValueError):
            category(["QQQ"]*20)

    def test_no_reuse_of_final_session(self):
        rows = [dict(i=i) for i in (272,292,293)]
        self.assertEqual(list(disjoint(rows)),[rows[0],rows[2]])

    def test_vote_cutoff_and_next_open(self):
        grid = list(range(293))
        daily = dict.fromkeys(range(252,273),"QQQ")
        bars = {s:{272:dict(o=100),292:dict(c=101 if s=="QQQ" else 100)} for s in ("QQQ","SPY")}
        row, = cases(grid,bars,daily)
        self.assertEqual((row["entry"],row["end"]),(272,292))
        self.assertAlmostEqual(row["gap"],.999/1.001)
