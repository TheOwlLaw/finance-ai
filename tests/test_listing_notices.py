import unittest
from analysis.listing_notices import identify, window, score, n


class ListingTests(unittest.TestCase):
    def test_mapping(self):
        args = ("8-K - Example (0000000001) (Filer)",
                "<b>Filed:</b> 2026-12-23 <br>Item 3.01:",
                n.parse_timestamp("2026-12-24T00:10Z"))
        self.assertEqual(identify(*args, {1: {"ABC"}}), "ABC")
        self.assertEqual(identify(*args, {1: {"ABC", "DEF"}}), "ambiguous or unknown")
        self.assertEqual(identify(args[0], args[1], args[2]+1440*n.MIN,
                                  {1: {"ABC"}}), "filing date mismatch")

    def test_cutoff_and_short_session(self):
        days = [dict(date="2026-12-23", open="09:30", close="16:00"),
                dict(date="2026-12-24", open="09:30", close="13:00")]
        seen = n.parse_timestamp("2026-12-23T14:46Z")
        times = window(days, seen)
        self.assertEqual(times[1], n.parse_timestamp("2026-12-24T17:50Z"))
        def quote(t, p):
            return {"t": (t-n.MIN/60).isoformat(), "bp": p-.01, "ap": p+.01,
                    "bs": 5, "as": 5}
        raw = [{"ABC": quote(t,p), "SPY": quote(t,500)}
               for t,p in zip(times,[100,98])]
        self.assertEqual(score("ABC", times, raw), -2)
        raw[1].pop("ABC")
        self.assertEqual(score("ABC", times, raw), "unavailable")
