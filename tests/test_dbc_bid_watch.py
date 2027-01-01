import unittest
from datetime import timedelta

from analysis.dbc_bid_watch import CLOSE, estimate


class BidCheck(unittest.TestCase):
    def setUp(self):
        self.now = CLOSE - timedelta(minutes=30)
        self.row = dict(plan="test", bid=28, ask=28.01, quote=self.now.isoformat())
        self.book = dict(cash=1, positions={"DBC": 3})
        self.report = dict(status="armed", first_session="2026-12-29", plan_hash="test",
                           stop_reason=None, books={"strategy": self.book})
        self.snap = dict(report=self.report, plan=dict(max_quote_age_seconds=15, max_spread_bps=15))

    def test_cash_and_bid(self):
        self.assertEqual(estimate(self.row, self.snap, self.now), 85)

    def test_expiration(self):
        for now in [self.now + timedelta(seconds=i) for i in (-1, 16)] + [CLOSE]:
            self.assertIsNone(estimate(self.row, self.snap, now))

    def test_quality(self):
        for change in [dict(error="Timeout"), dict(bid=float("nan")), dict(ask=27),
                       dict(ask=29), dict(plan="other"), dict(bid=0)]:
            self.assertIsNone(estimate(self.row | change, self.snap, self.now))

    def test_stopped_or_changed(self):
        self.report["stop_reason"] = "paused"
        self.assertIsNone(estimate(self.row, self.snap, self.now))
        self.report["stop_reason"] = None
        self.book["positions"]["SPY"] = 1
        self.assertIsNone(estimate(self.row, self.snap, self.now))
