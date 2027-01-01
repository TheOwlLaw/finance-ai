from datetime import datetime, timedelta
from unittest import TestCase

from finance_ai.automation import entry_session_block


class SessionTime(TestCase):
    def test_early_close(self):
        now = datetime.fromisoformat("2026-12-24T11:55:00-05:00")
        clock = dict(is_open=True, timestamp=now.isoformat(), next_close="2026-12-24T13:00:00-05:00")
        self.assertIn("insufficient", entry_session_block(clock, now, 3600))
        self.assertIsNone(entry_session_block(dict(clock, next_close="2026-12-24T16:00:00-05:00"), now, 3600))
        self.assertIsNone(entry_session_block(clock, now, 3599))
        self.assertTrue(entry_session_block(clock, now+timedelta(seconds=31), 60))
        self.assertTrue(entry_session_block(dict(clock, next_close=None), now, 60))
        self.assertTrue(entry_session_block(dict(clock, is_open=False), now, 60))
