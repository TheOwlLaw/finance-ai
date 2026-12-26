import unittest
from finance_ai.entry_calendar import reminder
from finance_ai.timeutils import parse_timestamp


class CalendarTest(unittest.TestCase):
    plan = dict(entry_window_start_minutes_after_open=5, entry_window_end_minutes_after_open=15)

    def test_exchange_offset_and_alarm(self):
        data = reminder("2026-12-28T09:30:00-05:00", self.plan, parse_timestamp("2026-12-26T14:00Z"))
        self.assertIn(b"DTSTART:20261228T143500Z\r\nDTEND:20261228T144500Z", data)
        self.assertIn(b"TRIGGER:-PT15M", data)
        self.assertTrue(all(len(line)<=75 for line in data.splitlines()))

    def test_no_past_alarm_or_stale_window(self):
        opening = "2026-06-01T09:30:00-04:00"
        now = parse_timestamp("2026-06-01T13:34Z")
        self.assertNotIn(b"VALARM", reminder(opening, self.plan, now))
        self.assertIsNone(reminder(opening, self.plan, parse_timestamp("2026-06-01T13:35Z")))
        self.assertIsNone(reminder("bad", self.plan, now))
