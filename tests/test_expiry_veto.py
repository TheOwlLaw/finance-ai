from unittest import TestCase

from analysis.expiry_veto import simulate, decisions


class ExpiryTests(TestCase):
    def test_costs_and_hold(self):
        days = ["a", "b"]
        bars = {"SPY": {"a": dict(o=100, c=110), "b": dict(o=105, c=99)}}
        result = simulate(days, bars, {"a": ("SPY", "SPY"), "b": ("SPY", None)}, 10)
        self.assertEqual(result["base"], result["spy"])
        self.assertEqual(result["base"]["trades"], 2)
        self.assertAlmostEqual(result["base"]["net"], .99 * .999 / 1.001 - 1)
        self.assertAlmostEqual(result["base"]["drawdown"], 99 * .999 / 110 - 1)
        self.assertAlmostEqual(result["veto"]["net"], 99 * .999 / (105 * 1.001) - 1)

    def test_next_open_only(self):
        days = list(range(128))
        bars = {"SPY": {d: dict(c=100 if d else 90) for d in days}}
        rule = dict(lookback=126, kind="momentum", rebalance_sessions=21, symbols=["SPY"])
        self.assertEqual(decisions(days, bars, rule), {127: ("SPY", "SPY")})
        bars["SPY"][127]["c"] = 200
        self.assertEqual(decisions(days, bars, rule), {127: ("SPY", "SPY")})

    def test_cash_idle(self):
        result = simulate(["a"], {"SPY": {"a": dict(o=1, c=2)}}, {"a": (None, None)}, 30)
        self.assertEqual(result["veto"], dict(net=0, drawdown=0, trades=0))
