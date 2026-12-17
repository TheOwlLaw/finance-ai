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


class PurchaseTests(TestCase):
    def test_explicit_ticker_only(self):
        from finance_ai.official_statements import purchase
        for headline in ['Rep. Jane Doe Buys Apple Stock, Buying Up To $15,000 Of AAPL - Example',
                         'Sen. Jane Doe Adds To Apple Position Again, Buying Up To $15,000 Of AAPL',
                         'President Donald Trump Buys Shares of Apple (NASDAQ:AAPL)',
                         'Apple (NASDAQ:AAPL) Stock Purchase Revealed by Rep. Jane M. Doe']:
            self.assertEqual(purchase(headline)['symbol'],'AAPL')
        for headline in ['Rep. Jane Doe Buys Shares of Apple','Rep. Doe Buys Shares of Calls (NYSE:ABC)',
                         'Trump Buys Shares of Apple (NASDAQ:AAPL)?','Trump Buys Shares of Apple (NASDAQ:aapl)',
                         'Trump Team Buys Shares of Apple (NASDAQ:AAPL)']:
            self.assertIsNone(purchase(headline))

    def test_purchase_attribution_and_ambiguity(self):
        from finance_ai.official_statements import purchase
        for verb in ('Purchases Shares of','purchases shares in','buys shares of'):
            title = f'Representative Jane Doe {verb} Apple (NASDAQ:AAPL) - Example'
            self.assertEqual(purchase(title)['symbol'],'AAPL')
        base = 'Sen. Jane Doe Buys Shares of Apple (NASDAQ:AAPL)'
        for title in [base+' and Tesla (NASDAQ:TSLA)',base+' - Tesla (NYSE:XYZ)',
                      base+' - Denied',base+' - Fake',base+' - $TSLA',
                      'Apple (NASDAQ:AAPL) Stock Purchase Revealed by Rep. Jane Doe Spouse',
                      'Rep. Jane Doe Buys Apple Stock, Buying Up To $0 Of AAPL',
                      'Rep. Jane Doe Buys Apple Stock, Buying Up To $1,00 Of AAPL']:
            with self.subTest(title=title):
                self.assertIsNone(purchase(title))

    def test_new_publication_then_seven_day_suppression(self):
        from contextlib import closing
        from finance_ai.headline_study import initialize,initialize_stories
        from finance_ai.official_statements import capture_purchases
        from finance_ai.timeutils import parse_timestamp
        with tempfile.TemporaryDirectory() as tmp, closing(sqlite3.connect(':memory:')) as study:
            path=Path(tmp)/'events.db'
            initialize(study)
            initialize_stories(study)
            with closing(sqlite3.connect(path)) as db:
                db.executescript("""CREATE TABLE events(id,provider,canonical_url);
                    CREATE TABLE event_versions(id,event_id,title,authority,retrieved_at,published_at,version);""")
                def run(day):
                    return capture_purchases(study,path,lambda:parse_timestamp(f'2026-12-{day:02}T14:10:00Z'))
                self.assertEqual(run(1),0)
                for i,(day,pub,expected) in enumerate([(1,1,0),(2,2,1),(3,3,0),(9,9,1)],1):
                    db.execute("INSERT INTO events VALUES (?,'Market-Moving Statements',?)",(i,f'https://example.org/{i}'))
                    db.execute("""INSERT INTO event_versions VALUES (?,?,'Rep. Doe Buys Shares of Apple (NASDAQ:AAPL)',
                        'secondary_news',?,?,1)""",(i,i,f'2026-12-{day:02}T14:09:00Z',f'2026-12-{pub:02}T14:00:00Z'))
                    db.commit()
                    self.assertEqual(run(day),expected)
                self.assertEqual(study.execute('SELECT count(*) FROM headline_calls').fetchone()[0],2)

    def test_reported_ceiling_is_not_an_amount_estimate(self):
        from finance_ai.official_statements import reported_ceiling
        for value, expected in [('100,000',100000),('5000',5000),('1,000,000',1000000),
                                ('10,00',None),('0',None),(',',None)]:
            headline = f'Rep. Doe Buys Apple Stock, Buying Up To ${value} Of AAPL - Example'
            self.assertEqual(reported_ceiling(headline),expected)
        self.assertIsNone(reported_ceiling('Trump Buys Shares of Apple (NASDAQ:AAPL) - $500,000'))

    def test_purchase_groups_use_registered_first_headline_only(self):
        from finance_ai.official_statements import purchase_audit, digest
        from unittest.mock import patch
        rows,calls=[],{}
        for i,(amount,day,score) in enumerate([('100,000','2026-12-18',0.0),
                ('15,000','2026-12-18',-.05),('50,000',None,None),
                ('100,000','duplicate',.25),('500,000','2026-12-18',.5),
                (None,'2026-12-18',.01)]):
            title=(f'Rep. Doe Buys Apple Stock, Buying Up To ${amount} Of AAPL' if amount else
                   'Rep. Doe Buys Shares of Apple (NASDAQ:AAPL)')
            url=f'https://example.org/{i}'
            rows.append(dict(url=url,headline=title,symbol='AAPL'))
            calls['purchase-'+digest(url)]=(title if i!=4 else 'Earlier title','AAPL',day,score)
        with patch('finance_ai.official_statements._study_calls',return_value=calls):
            details,summary=purchase_audit(None,rows)
        self.assertEqual([(r['registered'],r['scored'],r['mean']) for r in summary],
                         [(1,1,0.),(2,1,-.05),(1,1,.01)])
        self.assertEqual(details[4]['state'],'Outside study')
        self.assertIsNone(details[3]['score'])

class PurchaseTimingTests(TestCase):
    def test_prior_success_and_six_hour_boundary(self):
        from finance_ai.official_statements import receipt_timing, successful_purchase_searches
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'search.db'
            db = sqlite3.connect(path)
            db.execute('CREATE TABLE ingestion_runs(provider,search_kind,status,completed_at)')
            for kind,status,hour in [('purchase','ok',10),('general','ok',11),
                                     ('purchase','error',12),('purchase','ok',16)]:
                db.execute("INSERT INTO ingestion_runs VALUES ('Market-Moving Statements',?,?,?)",
                           (kind,status,f'2026-12-16T{hour}:00:00Z'))
            db.commit()
            db.close()
            history = successful_purchase_searches(path)
            self.assertEqual(len(history),2)
            row = dict(published='2026-12-16T10:00:00Z',observed='2026-12-16T16:00:00Z')
            self.assertEqual(receipt_timing(row,history),dict(delay_minutes=360,late=False,
                             coverage='Searched since publication'))
            row['published']='2026-12-16T09:59:59Z'
            self.assertTrue(receipt_timing(row,history)['late'])
            row['published']='2026-12-16T10:01:00Z'
            self.assertEqual(receipt_timing(row,history)['coverage'],'Published since last search')
            self.assertEqual(receipt_timing(row,[])['coverage'],'No prior success recorded')
            self.assertIsNone(receipt_timing({},history)['late'])
