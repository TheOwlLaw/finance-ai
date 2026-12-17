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


class CoverageTests(TestCase):
    def row(self, day, speaker='Trump', subject='Company', symbol='AAPL'):
        return dict(observed=f'2026-12-{day:02}T12:00:00Z', speaker=speaker,
                    subject=subject, symbol=symbol, url=f'https://example.org/{day}',
                    headline='Trump supports Apple')

    def test_fixed_window_and_distinct_subjects(self):
        from finance_ai.official_statements import coverage_groups
        for short, full in [('Trump','President Donald Trump'),
                            ('Sen. Jane Doe','Senator Jane Doe'),
                            ('Rep. Jane Doe','Representative Jane Doe')]:
            groups = coverage_groups([self.row(8,short),self.row(7,full),self.row(1,short)])
            self.assertEqual([g['reports'] for g in groups],[1,2])
            self.assertEqual(groups[-1]['first'],self.row(1,short))
        rows = [self.row(1),self.row(2,subject='Executive'),self.row(3,subject='Stock'),
                self.row(4,symbol='NVDA'),self.row(5,'Sen. Jane Doe')]
        self.assertEqual(len(coverage_groups(rows)),5)

    def test_later_score_cannot_replace_first(self):
        from finance_ai.official_statements import coverage_audit, digest, statement_policy
        from finance_ai.tagged_news import archive_path
        from contextlib import closing
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'events'
            first, later = self.row(1),self.row(2)
            with closing(sqlite3.connect(archive_path(path))) as db:
                db.executescript("""CREATE TABLE headline_calls(policy,article,version,symbol,session,excess);
                                  CREATE TABLE stories(article,version,title);""")
                for row,score in [(later,0.05),(first,0.0)]:
                    article = 'statement-'+digest(row['url'])
                    db.execute('INSERT INTO stories VALUES (?,1,?)',(article,row['headline']))
                    db.execute("INSERT INTO headline_calls VALUES (?,?,1,'AAPL','2026-12-03',?)",
                               (statement_policy(),article,score))
                    db.commit()
                    group, = coverage_audit(path,[later,first])
                    self.assertEqual(group['score'],None if row==later else 0.0)
                    self.assertEqual(group['state'],'Outside study' if row==later else 'Scored')
