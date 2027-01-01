from unittest import TestCase
from unittest.mock import Mock
from analysis.relative_ridge import allocate, walk, nonoverlapping_windows, PAIRS


class RidgeTests(TestCase):
    def test_cost_threshold(self):
        picks = allocate([(1,.001),(2,-.002),(3,-.003),(4,.001)],10)
        self.assertEqual([s for s,_ in picks.values()],["QQQ","QQQ","SPY","SPY"])

    def test_only_mature_outcomes(self):
        days = list(range(86))
        names = {s for pair in PAIRS for s in pair if s}
        bars = {s:{d:dict(o=100,c=100) for d in days[:-1]} for s in names}
        bars["QQQ"][84]["c"]=105
        model = Mock()
        gen = walk(model,days,bars)
        for _ in range(21):
            next(gen)
        model.observe.assert_not_called()
        self.assertEqual(next(gen)[0],85)
        model.observe.assert_called_once()
        self.assertAlmostEqual(model.observe.call_args.args[1],.05)

    def test_no_partial_holds(self):
        days = list(range(62))
        self.assertEqual(list(nonoverlapping_windows(days,dict.fromkeys(days,-.1))),[0,21])

    def test_dbc_signal_uses_dbc_outcomes_and_cost_buffer(self):
        days = list(range(86))
        bars = {s:{d:dict(o=100,c=100) for d in days[:-1]} for pair in PAIRS for s in pair if s}
        bars["QQQ"][84]["c"] = 120
        bars["DBC"][84]["c"] = 96
        model = Mock()
        list(walk(model,days[:-1],bars,asset="DBC"))
        model.observe.assert_called_once()
        self.assertAlmostEqual(model.observe.call_args.args[1],-.04)
        picks = allocate([(1,.005),(2,-.001),(3,-.003)],10,asset="DBC")
        self.assertEqual([s for s,_ in picks.values()],["DBC","DBC","SPY"])

    def test_disagreement_direction_and_final_incomplete_window(self):
        from analysis.dbc_ridge import disagreements,diagnose
        days = list(range(87))
        bars = {s:{d:dict(o=100,c=100) for d in days} for s in ("SPY","DBC")}
        bars["DBC"][84]["c"] = 102
        bars["SPY"][85]["c"] = 105
        rows = list(disagreements(days,bars,{64:1,65:-1,66:1},{64:0,65:1,66:1}))
        self.assertEqual([r["entry"] for r in rows],[64,65])
        self.assertAlmostEqual(rows[0]["advantage"],2*.999/1.001)
        self.assertAlmostEqual(rows[1]["advantage"],5*.999/1.001)
        self.assertEqual(diagnose(rows)["sensitivity"]["n"],1)
        self.assertEqual(diagnose([])["earliest"],dict(n=0))
