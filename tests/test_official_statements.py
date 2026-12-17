import sqlite3
import tempfile
from pathlib import Path
from unittest import TestCase

from finance_ai.official_statements import classify, reports


class StatementTests(TestCase):
    def test_subjects_and_uncertainty(self):
        self.assertEqual(classify('Trump says had to back Nvidia CEO to avoid crisis')['subject'],'Executive')
        self.assertEqual(classify('Sen. Jane Doe praises Boeing for new plant')['subject'],'Company')
        self.assertEqual(classify('Rep. Jane Doe urges investors to buy Microsoft shares')['subject'],'Stock')
        for text in ('Trump backs Boeing supplier','Trump backs Amazonian project',
                     'Trump praises Apple?','Trump backs Apple if plant opens',
                     'Trump denies backing Apple','Trump urges investors to buy Apple products',
                     'Trump administration supports Microsoft','Trump praises Microsoft rival'):
            self.assertIsNone(classify(text))

    def test_first_matching_version_and_source_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'events.db'
            db = sqlite3.connect(path)
            db.executescript("""
                CREATE TABLE events(id,provider,canonical_url);
                CREATE TABLE event_versions(id,event_id,title,authority,retrieved_at);
                INSERT INTO events VALUES (1,'Breaking World News','https://example.org/a'),
                   (2,'Market-Moving Statements','https://example.org/a'),
                   (3,'Breaking World News','javascript:bad'),(4,'Other','https://example.org/b');
                INSERT INTO event_versions VALUES (1,1,'Other','secondary_news','01'),
                   (2,1,'Trump praises Boeing','secondary_news','02'),
                   (3,2,'Trump praises Boeing','secondary_news','03'),
                   (4,3,'Trump praises Boeing','secondary_news','04'),
                   (5,4,'Trump praises Boeing','secondary_news','05');
            """)
            db.close()
            result = reports(path)
            self.assertEqual([(r['observed'],r['symbol']) for r in result],[('02','BA')])
