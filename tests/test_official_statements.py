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

    def test_forward_study_excludes_old_revised_late_duplicate_and_scores_next_open(self):
        from unittest.mock import Mock, patch
        from finance_ai.headline_study import refresh
        from finance_ai.timeutils import parse_timestamp
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'ledger.db'
            db = sqlite3.connect(path)
            db.executescript("""
                CREATE TABLE events(id,provider,canonical_url);
                CREATE TABLE event_versions(id INTEGER PRIMARY KEY,event_id,title,authority,retrieved_at,published_at,version);
            """)
            def add(i,url,version=1,created='2026-12-17T14:00:00Z'):
                db.execute("INSERT INTO events VALUES (?,'Breaking World News',?)",(i,'https://example.org/'+url))
                db.execute("INSERT INTO event_versions VALUES (?,?,?,'secondary_news',?,?,?)",
                           (i,i,'Sen. Jane Doe praises Boeing','2026-12-17T14:15:01Z',created,version))
                db.commit()
            broker, news, market = Mock(), Mock(), Mock()
            news._get.return_value = dict(news=[])
            broker.calendar.return_value = [dict(date=d,open='09:30',close='16:00')
                                             for d in ('2026-12-17','2026-12-18')]
            def run(stamp):
                with patch('finance_ai.headline_study.utc_now',return_value=parse_timestamp(stamp)):
                    return refresh(Path.cwd(),path,broker,news,market)
            try:
                add(1,'old')
                self.assertEqual(run('2026-12-17T14:00:00Z')['statement_calls'],0)
                add(2,'old')
                add(3,'edited',2)
                add(4,'late',created='2026-12-17T07:00:00Z')
                add(5,'eligible')
                add(6,'eligible')
                first = run('2026-12-17T14:15:02Z')
                self.assertEqual(first['statement_calls'],1)
                self.assertEqual(first['study'][0]['cohort'],'support company')
                self.assertEqual(run('2026-12-17T22:00:00Z')['study'][0]['scored'],0)
                market.daily_bars.assert_not_called()
                market.daily_bars.side_effect=lambda s,d,end:[dict(t=d+'T05:00:00Z',o=100,c=102 if s=='BA' else 100)]
                final=run('2026-12-18T22:00:00Z')
                self.assertEqual(final['statement_calls'],0)
                self.assertAlmostEqual(final['study'][0]['mean_excess'],1.02*.999/1.001-1)
            finally:
                db.close()
