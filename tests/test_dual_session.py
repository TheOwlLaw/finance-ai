from unittest import TestCase
from analysis.dual_session import ranking, components


class DualSessionTests(TestCase):
    def test_weaker_leg_and_no_future(self):
        bars = {s: {0: dict(c=100), 1: dict(o=o, c=c), 2: dict(o=1, c=1)}
                for s, o, c in [("A", 101, 150), ("B", 105, 111)]}
        data = components([0, 1, 2], bars)
        rule = dict(lookback=1, symbols=["A", "B"])
        pick, scores = ranking([0, 1, 2], data, rule, 1)
        self.assertEqual(pick, "B")
        for s in bars:
            x, y = scores[s]
            self.assertAlmostEqual((1+x)*(1+y), bars[s][1]["c"]/100)
        with self.assertRaises(ValueError):
            ranking([0, 1, 2], data, rule, 0)

    def test_cash_and_ties(self):
        rule = dict(lookback=1, symbols=["B", "A"])
        for opening, expected in [(99, None), (100, None), (102, "A")]:
            bars = {s: {0: dict(c=100), 1: dict(o=opening, c=110)} for s in rule["symbols"]}
            self.assertEqual(ranking([0, 1], components([0, 1], bars), rule, 1)[0], expected)
