from datetime import timedelta
from unittest import TestCase
from analysis.first_session_marks import bounds, parse_timestamp


class MarkTests(TestCase):
    def setUp(self):
        self.now = parse_timestamp("2026-12-29T14:50Z")
        self.books = dict(strategy=dict(cash=1, positions=dict(DBC=2)),
                          control=dict(cash=0, positions=dict(SPY=1)))
        self.plan = dict(initial_cash_each_leg=100,max_quote_age_seconds=15,
                         max_spread_bps=15,max_mark_skew_seconds=10)
        t = (self.now-timedelta(seconds=1)).isoformat()
        self.q = dict(DBC=dict(bid=49.49,ask=49.51,time=t),
                      SPY=dict(bid=99.99,ask=100.01,time=t))

    def test_bounds_cross_opposite_sides_and_preserve_cash(self):
        low, mid, high = bounds(self.books,self.q,self.now,self.plan)
        self.assertAlmostEqual(low,-.03)
        self.assertAlmostEqual(mid,0)
        self.assertAlmostEqual(high,.03)

    def test_unsynchronized_or_future_quotes(self):
        for age in (12,-1):
            self.q["DBC"]["time"] = (self.now-timedelta(seconds=age)).isoformat()
            with self.assertRaises(ValueError):
                bounds(self.books,self.q,self.now,self.plan)
