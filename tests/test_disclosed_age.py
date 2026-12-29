from unittest import TestCase
from analysis.disclosed_age import elapsed, parse_timestamp


class HeadlineAge(TestCase):
    days = [dict(date="2026-12-24",open="09:30",close="13:00"),
            dict(date="2026-12-28",open="09:30",close="16:00")]

    def test_holiday_and_short_day(self):
        end = parse_timestamp("2026-12-29T07:50Z")
        for at,minutes in [("24T13:06",600),("24T16:07",503),("25T08:00",390)]:
            self.assertEqual(elapsed(parse_timestamp("2026-12-"+at+"Z"),end,self.days),minutes)

    def test_partial_receipt_and_invalid_sequence(self):
        pub = parse_timestamp("2026-12-28T14:00Z")
        seen = parse_timestamp("2026-12-28T15:00Z")
        self.assertEqual(elapsed(pub,seen,self.days),30)
        with self.assertRaises(ValueError):
            elapsed(seen,pub,self.days)
        with self.assertRaises(ValueError):
            elapsed(pub,seen,self.days*2)
