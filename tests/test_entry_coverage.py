import sqlite3
from datetime import date
from unittest import TestCase
from finance_ai.entry_coverage import window


class EntryCoverage(TestCase):
    def test_boundaries_and_dst(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE ingestion_runs(started_at, completed_at, provider, status)')
        for month, hour in [(7,13),(12,14)]:
            day = date(2026,month,17)
            self.assertEqual(window(db,day)['starts'],0)
            for minute, status in [(34,'ok'),(35,'ok'),(36,'ok'),(42,'failed'),(45,'ok')]:
                stamp = f'{day}T{hour}:{minute}:00+00:00'
                db.execute('INSERT INTO ingestion_runs VALUES(?,?,?,?)',
                           (stamp,stamp,status,status))
            result = window(db,day)
            self.assertEqual((result['starts'],result['successful_providers']),(3,1))
            self.assertIn(':34:', result['prior_completion_utc'])
            self.assertIn(':45:', result['next_start_utc'])

    def test_dashboard_window(self):
        from finance_ai.trial_ui import window_text
        plan = dict(entry_window_start_minutes_after_open=5, entry_window_end_minutes_after_open=15)
        label = window_text('2026-12-18T14:30:00+00:00', plan)
        self.assertIn('09:35 to 09:45 ET', label)
        self.assertIn('14:35 to 14:45 UTC', label)
