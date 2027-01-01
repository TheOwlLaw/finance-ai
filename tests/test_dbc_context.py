import unittest

from analysis.dbc_context import events, nonoverlapping, summarize


class ContextTests(unittest.TestCase):
    def test_signal_precedes_both_opens(self):
        strategy = dict(symbols=["SPY", "DBC"], kind="momentum", lookback=2)
        days = list("abcdef")
        bars = {s: {d: dict(o=10, c=10) for d in days} for s in strategy["symbols"]}
        bars["DBC"]["c"]["c"] = 11
        bars["DBC"]["d"]["c"] = 1
        bars["DBC"]["f"]["o"] = 12
        rows = list(events(days, bars, strategy, 2))
        self.assertEqual(rows, [("sole positive", "d", "f", {"DBC": 1.2, "SPY": 1})])
        self.assertEqual(list(events(days[:-1], bars, strategy, 2)), [])

    def test_boundary_and_cost(self):
        rows = [(None, a, b, {"DBC": 1.001, "SPY": 1}) for a, b in ("ac", "bd", "ce")]
        self.assertEqual(list(nonoverlapping(rows)), rows[::2])
        self.assertEqual(summarize(rows)[1], 3)
        self.assertEqual(summarize(rows, 30)[1], 0)
