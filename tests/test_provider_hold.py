from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase

from finance_ai.trial_monitor import provider_hold_detail


class HoldTests(TestCase):
    def test_only_latest_finished_active_sources(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"sources.db"
            db = sqlite3.connect(path)
            try:
                db.executescript("""
                    CREATE TABLE provider_state(provider, active);
                    CREATE TABLE ingestion_runs(id INTEGER PRIMARY KEY, provider, status);
                    INSERT INTO provider_state VALUES ('NASA',1),('Fed',1),('Inactive',0),('New',1);
                    INSERT INTO ingestion_runs(provider,status) VALUES
                        ('NASA','error'),('NASA','running'),('Fed','error'),('Fed','ok');
                """)
                message = provider_hold_detail(path)
                self.assertIn("NASA (error)", message)
                self.assertIn("New (no completed check)", message)
                self.assertNotIn("Fed", message)
                self.assertNotIn("Inactive", message)
                db.executescript("INSERT INTO ingestion_runs(provider,status) VALUES ('NASA','ok'),('New','ok');")
                self.assertIn("remains paused", provider_hold_detail(path))
            finally:
                db.close()
