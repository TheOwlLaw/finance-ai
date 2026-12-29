from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import json

from finance_ai.entry_report import parse_timestamp, summary


class Readiness(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root/"logs").mkdir()
        self.path = self.root/"logs/entry-20261224.log"
        self.opening = "2026-12-24T14:30:00Z"
        self.header = dict(due="2026-12-23T21:17:00Z", opening=self.opening)
        self.result = dict(checked="2026-12-23T21:18:00Z", status="preflight_passed",
                           signal_session="2026-12-23", target="DBC", next_open=self.opening,
                           quote="pending_entry_window", failed=[])

    def read(self, *rows, now="2026-12-23T21:20:00Z"):
        self.path.write_text(chr(10).join(json.dumps(r) for r in (self.header, *rows)))
        return summary(self.root, self.opening, parse_timestamp(now),
                       dict(strategy=dict(symbols=["DBC"]), benchmark="SPY"))

    def test_pending_overdue_and_expired(self):
        self.assertIn("scheduled", self.read(now="2026-12-23T21:05:00Z")[1])
        self.assertIn("Waiting", self.read()[1])
        self.assertEqual(self.read(now="2026-12-23T22:00:00Z")[0], "warning")
        self.assertIsNone(self.read(self.result, now=self.opening))

    def test_checked_and_blocked(self):
        self.assertIn("DBC", self.read(self.result)[1])
        blocked = dict(self.result, failed=["buying_power_sufficient"], status="preflight_blocked")
        self.assertIn("combined buying power", self.read(blocked)[1])
        with self.assertRaises(ValueError):
            self.read(dict(blocked, status="preflight_passed"))

    def test_wrong_date_and_future(self):
        with self.assertRaises(ValueError):
            self.read(dict(self.result, signal_session="2026-12-22"))
        with self.assertRaises(ValueError):
            self.read(self.result, now="2026-12-23T21:17:30Z")

    def test_only_verified_upcoming_selection_is_displayable(self):
        from finance_ai.entry_report import readiness
        def preview(now="2026-12-23T21:20:00Z"):
            return readiness(self.root, self.opening, parse_timestamp(now),
                             dict(strategy=dict(symbols=["DBC"]), benchmark="SPY"))[1]
        self.read()
        self.assertIsNone(preview())
        self.read(self.result)
        self.assertEqual(preview(), dict(target="DBC", signal_session="2026-12-23"))
        self.assertIsNone(preview(self.opening))
        self.read(dict(self.result, target=None))
        self.assertIsNone(preview()["target"])
        self.read(dict(self.result, failed=["execution_enabled"], status="preflight_blocked"))
        self.assertIsNone(preview())

    def test_final_recheck_supersedes_overnight_preview(self):
        from finance_ai.entry_report import readiness
        def check(time):
            return readiness(self.root, self.opening, parse_timestamp("2026-12-24T"+time+"Z"),
                             dict(strategy=dict(symbols=["DBC"]), benchmark="SPY"))
        self.assertEqual(check("14:25:00")[0][0], "warning")
        self.read(self.result)
        self.assertEqual(check("14:19:59")[1]["target"], "DBC")
        note, preview = check("14:20:00")
        self.assertIsNone(preview)
        self.assertIn("Waiting", note[1])
        note, preview = check("14:25:00")
        self.assertIsNone(preview)
        self.assertEqual(note[0], "warning")
        self.read(self.result, dict(self.result, checked="2026-12-24T14:20:00Z"),
                  now="2026-12-24T14:29:59Z")
        self.assertEqual(check("14:29:59")[1]["target"], "DBC")
        self.assertEqual(check("14:30:00"), (None, None))
