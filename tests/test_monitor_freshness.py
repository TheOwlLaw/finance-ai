from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from finance_ai.monitor_freshness import warning, parse_timestamp, timedelta


class Monitor(TestCase):
    def test_age(self):
        with TemporaryDirectory() as root:
            now = parse_timestamp("2027-01-01T07:00Z")
            p = Path(root)/"logs"/"local-watchdog-status.json"
            self.assertIsNone(warning(root, now))
            p.parent.mkdir()
            p.write_text("{")
            self.assertIn("Cannot verify", warning(root, now))
            p.write_text('{"checked_at":"2027-01-01T07:00Z"}',encoding="utf-8-sig")
            self.assertIsNone(warning(root,now))
            self.assertIn("Automatic recovery",warning(root,now+timedelta(minutes=10)))
            self.assertIn("Cannot verify",warning(root,now-timedelta(minutes=2)))
