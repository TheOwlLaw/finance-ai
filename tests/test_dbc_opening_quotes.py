from datetime import datetime, timezone
from unittest import TestCase
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from analysis.dbc_opening_quotes import paired, replay, collect


class OpeningQuotes(TestCase):
    def test_empty_response_and_strict_prior_quote(self):
        now = datetime.now(timezone.utc)
        with TemporaryDirectory() as folder, patch("analysis.dbc_seconds.ROOT", Path(folder)):
            market = Mock(feed="iex")
            market._get.return_value = {"quotes": None}
            self.assertEqual(collect(market, now, 600, 15, "DBC"), [])
        plan = dict(max_quote_age_seconds=15, max_spread_bps=15, max_mark_skew_seconds=10)
        q = dict(t=now.isoformat(), bp=100, ap=100.01, bs=1, **{"as": 1})
        pairs, flags = paired({"DBC":[q], "SPY":[q]}, now, 17, plan)
        self.assertEqual(list(pairs), list(range(1, 16)))
        self.assertEqual(flags["DBC stale"], 2)

    def test_price_sides_adjustment_and_missing_exit(self):
        rows = [dict(entry="a", exit_day="b", moves={"DBC":1.1, "SPY":1})]
        raw = {s: {"a":{"o":100}, "b":{"o":100}} for s in ("DBC","SPY")}
        quote = dict(bp=99, ap=100)
        pairs = {d:{1:{"DBC":quote, "SPY":quote}} for d in ("a","b")}
        self.assertEqual(replay(rows,raw,pairs,10)["matched_open_pp"],round(10*9990/10010,3))
        self.assertEqual(replay(rows,raw,pairs,10)["mean_pp"],round(9.9*9990/10010,3))
        self.assertIsNone(replay(rows,raw,pairs,10,60)["mean_pp"])
        pairs["b"] = {}
        self.assertEqual(replay(rows,raw,pairs,10)["covered"],0)

    def test_pre_rotation_midpoint_and_delayed_mark(self):
        from analysis.dbc_opening_marks import mark, delayed
        plan = dict(initial_cash_each_leg=100, max_buy_notional=150, cost_bps_each_fill=10)
        row = dict(entry="a", exit_day="b", moves={"DBC":1, "SPY":1})
        bars = {s: {d:{"o":100} for d in "abc"} for s in ("DBC","SPY")}
        q = dict(bp=99.9, ap=100)
        pairs = {"a":{0:{"DBC":q, "SPY":q}}, "b":{},
                 "c":{45:{"DBC":dict(bp=109.9, ap=110), "SPY":q}}}
        self.assertIsNone(mark(plan, row, bars, pairs))
        later = delayed(row, "c", bars)
        self.assertAlmostEqual(mark(plan, later, bars, pairs), 9.99)
        self.assertEqual(row["exit_day"], "b")
        pairs["a"] = {}
        self.assertIsNone(mark(plan, later, bars, pairs))
