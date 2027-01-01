import json
from unittest import TestCase
from unittest.mock import patch

from analysis.next_entry_check import window, inspect


class EntryCheck(TestCase):
    days = [dict(date="2026-12-24", close="13:00"), dict(date="2026-12-28", open="09:30")]

    def test_early_close_and_consecutive_dates(self):
        due, opening = window(self.days, "2026-12-24", "2026-12-28")
        self.assertEqual(due.isoformat(), "2026-12-24T13:17:00-05:00")
        with self.assertRaises(ValueError):
            window(self.days, "2026-12-24", "2026-12-29")

    @patch("analysis.next_entry_check.subprocess.run")
    def test_blocked_and_stale(self, run):
        _, opening = window(self.days, "2026-12-24", "2026-12-28")
        run.return_value.stdout = json.dumps(dict(status="preflight_blocked",
            signal_session="2026-12-24", next_open=opening.isoformat(), target="QQQ",
            checks=dict(account=True, enabled=False), execution={}, live_quote_check="pending"))
        self.assertEqual(inspect("2026-12-24", opening)["failed"], ["enabled"])
        self.assertEqual(run.call_args.args[0][1:], ["-m", "finance_ai.cli", "trial-preflight"])
        with self.assertRaises(ValueError):
            inspect("2026-12-23", opening)
