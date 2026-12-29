import unittest
from analysis.dbc_semivariance import balance, evaluate, summary


class TestBalance(unittest.TestCase):
    def test_squared_moves(self):
        self.assertAlmostEqual(balance([1]*20+[2,.5]),-.6)
        self.assertEqual(balance([1]*22),0)
        with self.assertRaises(ValueError):
            balance([0]*22)

    def test_entry_and_future_prices_do_not_change_signal(self):
        days = list(range(64))
        bars = {s:{d:dict(o=1,c=1) for d in days} for s in ("DBC","SPY")}
        bars["DBC"][21]["c"] = 2
        bars["DBC"][22]["c"] = .001
        bars["DBC"][42]["c"] = .9
        rows = list(evaluate(days,bars,[44,43,42,22]))
        self.assertEqual([r[0] for r in rows],[22,43])
        self.assertEqual(rows[0][1],1)
        self.assertLess(rows[1][1],0)
        self.assertLess(rows[0][2],0)

    def test_gain_is_relative_to_holding_dbc(self):
        r = summary([("a",-1,-3),("b",0,-5),("c",-1,1)])
        self.assertEqual(r["correct"],1)
        self.assertAlmostEqual(r["gain_pp"],2/3)
        self.assertAlmostEqual(r["without_best_pp"],-.5)
