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
