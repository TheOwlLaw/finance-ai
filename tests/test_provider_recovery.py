import sqlite3
import unittest
from datetime import datetime, timedelta, timezone

from finance_ai.provider_recovery import interruptions
from finance_ai.timeutils import isoformat


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 29, 14, tzinfo=timezone.utc)
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("CREATE TABLE ingestion_runs(id INTEGER PRIMARY KEY, provider, completed_at, status, error)")

    def check_run(self, provider, seconds, status="error"):
        stamp = isoformat(self.now - timedelta(seconds=seconds))
        self.db.execute("INSERT INTO ingestion_runs VALUES(NULL,?,?,?,?)",
                        (provider, stamp, status, "429 secret"))

    def test_independent_recovery(self):
        self.check_run("A", 200)
        self.check_run("B", 150)
        self.check_run("A", 100)
        self.check_run("A", 50, "ok")
        self.check_run("B", 10, "running")
        b, a = interruptions(self.db, self.now)
        self.assertIsNone(b["end"])
        self.assertEqual(a["failures"], 2)
        self.assertEqual((a["end"] - a["start"]).total_seconds(), 150)
        self.assertEqual(a["reason"], "Rate limited")
        self.assertNotIn("secret", repr(a))

    def test_window_and_recurrence(self):
        self.check_run("A", 21601)
        self.check_run("A", 300)
        self.check_run("A", 200, "ok")
        self.check_run("A", 100)
        self.check_run("A", -1, "ok")
        latest, earlier = interruptions(self.db, self.now)
        self.assertIsNone(latest["end"])
        self.assertEqual(earlier["failures"], 1)
