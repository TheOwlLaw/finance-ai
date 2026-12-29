from itertools import combinations
from unittest import TestCase

from analysis.dbc_start_bounds import bounds, matches


class StartBoundsTests(TestCase):
    def test_against_exhaustive_selection(self):
        rows = [dict(entry=i, end=i+2, gap=g)
                for i, g in enumerate([1, -2, 8, 0, 7, -2, 1, -5, 2])]
        choices = [c for n in range(len(rows)+1) for c in combinations(rows, n)
                   if all(a["end"] < b["entry"] for a,b in zip(c, c[1:]))]
        n = max(map(len, choices))
        best = [c for c in choices if len(c) == n]
        means = [round(sum(r["gap"] for r in c)/n, 3) for c in best]
        wins = [sum(r["gap"] > 0 for r in c) for c in best]
        self.assertEqual(bounds(reversed(rows), lambda r: r["gap"]),
                         dict(n=n, mean_pp=(min(means), max(means)), wins=(min(wins), max(wins))))

    def test_only_prior_closes(self):
        days = list(range(4))
        bars = {s: {i: {"c": c} for i,c in enumerate(prices)}
                for s,prices in [("DBC", [10,12,9,100]), ("SPY", [10,9,11,1])]}
        self.assertTrue(matches(days, bars, 3, "DBC", 2))
        self.assertFalse(matches(days, bars, 3, "QQQ", 2))
        self.assertFalse(matches(days, bars, 2, "DBC", 2))
        bars["DBC"][2]["c"] = 10
        self.assertFalse(matches(days, bars, 3, "DBC", 2))
