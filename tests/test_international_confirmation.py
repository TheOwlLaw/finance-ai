from unittest import TestCase
from analysis.international_confirmation import decisions, signals


class InternationalConfirmation(TestCase):
    strategy = dict(kind="momentum", lookback=2, symbols=["SPY","EFA","EEM","DBC"])

    def test_requires_all_three_and_prior_close(self):
        days = ["a","b","c","d"]
        bars = {s: {d: {"c": p} for d,p in zip(days, [100,100,v,999])}
                for s,v in zip(self.strategy["symbols"], [99,100,101,110])}
        self.assertEqual(list(decisions(days,bars,self.strategy)),
                         [("d",dict(rotation="DBC",domestic="DBC",global_check="SPY"))])
        bars["EEM"]["c"]["c"] = 98
        self.assertEqual(dict(decisions(days,bars,self.strategy))["d"]["global_check"],"DBC")

    def test_no_positive_leader_and_short_history(self):
        history = {s:[100,98,99] for s in self.strategy["symbols"]}
        self.assertIsNone(signals(history,self.strategy)["global_check"])
        history["SPY"].pop()
        with self.assertRaises(ValueError):
            signals(history,self.strategy)
