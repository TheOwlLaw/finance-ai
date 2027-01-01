from unittest import TestCase
from analysis.filing_peer_filter import peer_window, timing_gain


class PeerFilterTests(TestCase):
    def test_signal_precedes_entry(self):
        dates = list(range(27))
        bars = {s: {i: dict(o=100, c=100) for i in dates} for s in ("SPY", "XLY")}
        bars["XLY"][21]["c"] = 90
        bars["XLY"][22] = dict(o=200, c=300)
        bars["XLY"][26]["c"] = 220
        past, future = peer_window(dates, bars, "XLY", 21)
        self.assertAlmostEqual(past, -10)
        self.assertAlmostEqual(future, 10*9990/10010)
        for index in (20, 22):
            with self.assertRaises(ValueError):
                peer_window(dates, bars, "XLY", index)

    def test_constant_underperformance_has_no_timing_value(self):
        self.assertEqual(timing_gain([(1,-2), (-1,-2)]), 0)
        self.assertEqual(timing_gain([(1,2), (0,-2)]), 1)
