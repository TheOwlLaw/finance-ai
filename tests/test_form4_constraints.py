import unittest
from datetime import datetime, timedelta

from analysis.form4_constraints import audit, point_reason, NY


def quote(t, price):
    return dict(bid=price - .01, ask=price, time=(t - timedelta(seconds=1)).isoformat())


class ConstraintTests(unittest.TestCase):
    def test_whole_share_boundary(self):
        days = {}
        asset = dict(symbol="ABC", tradable=True, fractionable=False)
        for n in range(5):
            day = datetime(2026, 12, 7 + n, tzinfo=NY)
            pair = {}
            for label, t in (("Entry", day.replace(hour=9, minute=35)),
                             ("Exit", day.replace(hour=15, minute=59, second=55))):
                pair[label] = dict(ABC=quote(t, 25 if n < 3 else 26), SPY=quote(t, 700))
            days[day.date().isoformat()] = pair
        self.assertEqual(audit("ABC", asset, days)["added"], 1)
        self.assertEqual(audit("ABC", asset, days, 24.99)["added"], 0)
        days["2026-12-07"]["Exit"]["ABC"] = dict(error="missing")
        self.assertEqual(audit("ABC", asset, days)["added"], 0)

    def test_timing_and_spread(self):
        t = datetime(2026, 12, 14, 9, 35, tzinfo=NY)
        pair = dict(SPY=quote(t, 700), ABC=quote(t - timedelta(seconds=6), 20))
        self.assertEqual(point_reason(pair, "ABC", t), "skew")
        pair["ABC"] = quote(t, 1)
        self.assertEqual(point_reason(pair, "ABC", t), "spread")
        pair["ABC"] = quote(t + timedelta(seconds=1), 20)
        with self.assertRaises(ValueError):
            point_reason(pair, "ABC", t)
