from datetime import date
from unittest import TestCase
from analysis.ownership_sessions import compare, review_notes


class SessionTests(TestCase):
    def test_holiday_and_mixed_transaction_dates(self):
        calendar = [date(2026,12,d) for d in (22,23,24,28,29)]
        stamp = "2026-12-29T01:00:00Z"
        result = dict(symbol="MITT", insider=True, plan=False, sales=False,
                      purchases=[dict(day=d.isoformat(), direct=True, security="Common Stock",
                                      shares="1", price="10") for d in calendar])
        self.assertEqual(compare(result, stamp, calendar), (10,30))
        self.assertEqual(compare(dict(result,plan=True), stamp, calendar), (0,0))
        with self.assertRaises(ValueError):
            compare(result, stamp, calendar[:3])

    def test_linked_notes(self):
        for note in ("Dividend Reinvestment Plan Acquisition", "Employee Stock Purchase Acquisition"):
            self.assertEqual(review_notes(dict(linked=[note])), "Plan acquisition mentioned")
        self.assertEqual(review_notes(dict(linked=["translated from New Taiwan dollars"])),
                         "Check currency and share class")
