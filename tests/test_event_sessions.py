from unittest import TestCase
from analysis.event_sessions import summarize


class SessionAudit(TestCase):
    def test_early_close_and_duplicate_assessments(self):
        calendar = {"2026-12-24": dict(date="2026-12-24", open="09:30", close="13:00")}
        pre = "2026-12-24T14:29:59Z"
        opened = "2026-12-24T14:30:00Z"
        closed = "2026-12-24T18:00:00Z"
        rows = [(1, pre, opened, "freshness", "NO_ACTION"),
                (1, pre, opened, "importance", "NO_ACTION"),
                (2, opened, closed, "market_data", "NO_ACTION")]
        counts = summarize(rows, calendar)
        self.assertEqual(counts["assessed", True], 2)
        self.assertEqual(counts["unique events", True], 1)
        self.assertEqual(counts["market_data", False], 1)
        self.assertEqual(counts["received in session", False], 1)
        self.assertEqual(counts["received in session", True], 0)
