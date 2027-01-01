from unittest import TestCase

from analysis.berkshire_forms import parse
from analysis.berkshire_returns import windows, shift, gap


class PurchaseStudy(TestCase):
    def test_next_session_overlap_and_pending(self):
        days = list("abcdefg")
        rows = [(day, day, ("LEN", "LEN.B")) for day in "abc"]
        first, second, third = windows(rows, days)
        self.assertEqual(first[2][:2], ("b", "f"))
        self.assertEqual(second[1], "overlap")
        self.assertEqual(third[1], "pending")
        delayed = shift(first[2], days)
        self.assertEqual(delayed[:2], ("c", "g"))
        self.assertIsNone(shift(delayed, days))

    def test_equal_weight_and_costs(self):
        bars = {s: {"a": {"o": 100}, "b": {"c": c}}
                for s, c in zip(("LEN", "LEN.B", "SPY"), (110, 90, 100))}
        window = ("a", "b", ("LEN", "LEN.B"))
        self.assertAlmostEqual(gap(bars, window, 10), 0)
        self.assertLess(gap(bars, window, 50), -0.79)

    def test_owner_and_issuer(self):
        raw = b"""<XML><doc><issuerCik>1067983</issuerCik>
        <rptOwnerCik>1067983</rptOwnerCik><transactionCode>P</transactionCode>
        </doc></XML>"""
        self.assertEqual(parse(raw)[0], "other")
        self.assertEqual(parse(raw.replace(b"1067983", b"1", 1))[0], "other security")
        self.assertEqual(parse(raw.replace(b"1067983", b"1"))[0], "other")


class HistoricalControls(TestCase):
    def test_no_filing_or_future_bars_required(self):
        from analysis.berkshire_controls import matches, momentum
        days = list(range(300))
        bars = {s: {i: {"c": 100} for i in range(270)} for s in ("SPY", "DAL")}
        bars["DAL"][269]["c"] = 105
        self.assertAlmostEqual(momentum(days, bars, 270, ("DAL",)), 5)
        controls = matches(days, bars, 270, ("DAL",))
        self.assertEqual(len(controls), 10)
        occupied = set()
        for start, end, _ in controls:
            self.assertLess(end, 264)
            self.assertEqual(end - start, 4)
            occupied.update(range(start, end + 1))
        self.assertEqual(len(occupied), 50)
        with self.assertRaises(ValueError):
            matches(days, bars, 100, ("DAL",))

    def test_closest_match_uses_relative_move(self):
        from analysis.berkshire_controls import matches
        days = list(range(300))
        bars = {s: {i: {"c": 100} for i in days} for s in ("SPY", "DAL")}
        bars["SPY"][269]["c"] = 110
        bars["SPY"][100]["c"] = 110
        self.assertEqual(matches(days, bars, 270, ("DAL",), 1)[0][:2], (102, 106))
