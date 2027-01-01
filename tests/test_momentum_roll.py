from unittest import TestCase
from analysis.momentum_roll import path


class RollTests(TestCase):
    def test_flat_window_and_cash_threshold(self):
        days = list("abcde")
        bars = {s: {d: {"c": c} for d, c in zip(days, prices)}
                for s, prices in {"A": [1, 2, 5, 10, 10], "B": [3, 3, 3, 3, 3]}.items()}
        rule = dict(kind="momentum", symbols=["A", "B"], lookback=2)
        rows = path(days, bars, rule, 2)
        self.assertEqual([r["anchor"] for r in rows], days)
        self.assertEqual([r["pick"] for r in rows], ["A", "A", "A", None, None])
        self.assertAlmostEqual(rows[2]["cushion"], .5)
        self.assertIsNone(rows[3]["cushion"])
        bars["A"]["e"]["c"] = 50
        self.assertEqual(rows[:2], path(days, bars, rule, 2)[:2])

    def test_competitor_and_incomplete_history(self):
        days = list("abcd")
        bars = {s: {d: {"c": c} for d, c in zip(days, prices)}
                for s, prices in {"A": [1, 1, 1, 2], "B": [1, 1, 1, 1.5]}.items()}
        rule = dict(kind="momentum", symbols=["A", "B"], lookback=2)
        self.assertAlmostEqual(path(days, bars, rule, 1)[1]["cushion"], .25)
        with self.assertRaises(ValueError):
            path(days, bars, rule, 2)
