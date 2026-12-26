from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from finance_ai.providers.official import FederalReserveAdapter
from finance_ai.storage import Database
from finance_ai.timeutils import parse_timestamp


def section(year, count=8):
    months = ['January','March','April','June','July','September','October','December']
    return f'<h4>{year} FOMC Meetings</h4>' + ''.join(
        f'<div class="fomc-meeting__month"><strong>{m}</strong></div>'
        '<div class="fomc-meeting__date">8-9*</div>Minutes released February 19'
        for m in months[:count])


class CalendarTests(TestCase):
    def setUp(self):
        self.adapter = FederalReserveAdapter('test')
        self.rows = self.adapter.meetings(section(2026)+section(2025)+section(2027),2026)

    def test_year_boundaries_minutes_and_dst(self):
        self.assertEqual(len(self.rows),16)
        self.assertEqual(self.rows[0].expected_release_at.hour,19)
        self.assertEqual(self.rows[4].expected_release_at.hour,18)
        self.assertTrue(all(r.expected_release_at.day==9 for r in self.rows))
        self.assertEqual(self.rows[-1].external_id,'fomc-2027-12-09')
        for html in [section(2025),section(2026,7),section(2026)*2]:
            with self.assertRaises(ValueError):
                self.adapter.meetings(html,2026)

    def test_repair_preserves_history_and_prevents_false_matches(self):
        with TemporaryDirectory() as tmp:
            db = Database(Path(tmp)/'calendar.db')
            db.initialize()
            date = parse_timestamp('2026-12-15T19:00:00Z')
            old = replace(self.rows[0],external_id='fomc-2026-12-15',expected_release_at=date,source_metadata={})
            db.store_scheduled_releases([old],date)
            with self.assertRaises(ValueError):
                db.store_scheduled_releases(self.rows[:2],date)
            self.assertTrue(db.match_scheduled_release(old.provider,old.category,old.title,date))
            db.store_scheduled_releases(self.rows,date)
            self.assertIsNone(db.match_scheduled_release(old.provider,old.category,old.title,date))
            good = self.rows[0]
            self.assertTrue(db.match_scheduled_release(good.provider,good.category,good.title,good.expected_release_at))
            db.store_scheduled_releases(self.rows,date)
            with db.connect() as c:
                counts = dict(c.execute('SELECT status,count(*) FROM scheduled_releases GROUP BY status'))
            self.assertEqual(counts,dict(upcoming=15,published=1,superseded=1))
