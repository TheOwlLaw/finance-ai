from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from finance_ai.headline_study import refresh
from finance_ai.timeutils import parse_timestamp


class StudyTests(TestCase):
    def test_forward_only_then_costs_and_retry(self):
        now = parse_timestamp('2026-12-16T14:16:00Z')
        broker,news,market = Mock(),Mock(),Mock()
        broker.calendar.return_value = [dict(date=d,open='09:30',close='16:00') for d in ('2026-12-16','2026-12-17')]
        row = dict(id=1,headline='AMD raises revenue guidance',symbols=['AMD'],created_at=now.isoformat(),url='https://example.org/a')
        news._get.return_value = dict(news=[row,dict(row,id=2),dict(row,id=3,symbols=['MSFT'],headline='MSFT may win contract'),
            dict(row,id=4,symbols=['MSFT','OTHER']),dict(row,id=5,symbols=['PFE'],created_at=(now-timedelta(hours=1)).isoformat())])
        with TemporaryDirectory() as tmp,patch('finance_ai.tagged_news.utc_now',return_value=now),patch(
                'finance_ai.headline_study.utc_now',return_value=now) as clock:
            def check():
                return {r['cohort']:r for r in refresh(Path.cwd(),Path(tmp)/'test',broker,news,market)['study']}
            first = check()
            self.assertEqual(first['positive']['calls'],1)
            self.assertEqual(first['comparison']['calls'],1)
            clock.return_value = now+timedelta(hours=8)
            self.assertEqual(check()['positive']['scored'],0)
            market.daily_bars.assert_not_called()
            clock.return_value = now+timedelta(hours=32)
            market.daily_bars.return_value = []
            self.assertEqual(check()['positive']['scored'],0)
            market.daily_bars.side_effect = lambda s,d,end:[dict(t=d+'T05:00:00Z',o=100,c=110 if s=='AMD' else 100)]
            self.assertEqual(check()['comparison']['scored'],1)
            self.assertAlmostEqual(check()['positive']['mean_excess'],1.1*.999/1.001-1)
            broker.calendar.assert_called_once()

    def test_rating_is_separate_from_first_company_story(self):
        now = parse_timestamp('2026-12-16T14:00:00Z')
        broker, news, market = Mock(), Mock(), Mock()
        broker.calendar.return_value = [dict(date='2026-12-16', open='09:30', close='16:00')]
        row = dict(id=1, headline='Pfizer launches product', symbols=['PFE'],
                   created_at=now.isoformat(), url='https://example.org/a')
        news._get.return_value = dict(news=[row,
            dict(row,id=2,headline='HSBC Upgrades Pfizer to Buy'),
            dict(row,id=3,headline='Other Bank Downgrades Pfizer to Sell'),
            dict(row,id=4,headline='JPMorgan Upgrades Roblox Corporation to Buy',symbols=['JPM'])])
        with TemporaryDirectory() as tmp, patch('finance_ai.tagged_news.utc_now',return_value=now), patch(
                'finance_ai.headline_study.utc_now',return_value=now) as clock:
            def check():
                return {r['cohort']:r for r in refresh(Path.cwd(),Path(tmp)/'db',broker,news,market)['study']}
            first = check()
            self.assertEqual(set(first), {'comparison','upgrade'})
            self.assertEqual(first['comparison']['calls'],2)
            self.assertEqual(first['upgrade']['calls'],1)
            clock.return_value = now + timedelta(hours=8)
            market.daily_bars.side_effect = lambda s,d,end:[dict(t=d+'T05:00:00Z',o=100,c=102 if s=='PFE' else 100)]
            for _ in range(3):
                result = check()
            self.assertEqual(result['comparison']['scored'],2)
            self.assertAlmostEqual(result['upgrade']['mean_excess'],1.02*.999/1.001-1)

    def test_rating_target_and_direction(self):
        import json
        from finance_ai.headline_study import rating_change
        plan = json.loads(Path('config/issuer_headline_v2.json').read_text())
        self.assertEqual(rating_change(plan,'COST','Jefferies Downgrades Costco Wholesale to Hold From Buy'),'downgrade')
        for title in ('JPMorgan Upgrades Roblox Corporation to Buy', 'Bank May Upgrade JPMorgan to Buy',
                      'Bank Upgrades JPMorgan to Buy?', 'Bank Upgrades JPMorgan Funds to Buy'):
            self.assertIsNone(rating_change(plan,'JPM',title))

    def test_price_target_numeric_direction_and_conflicts(self):
        import json
        from finance_ai.headline_study import target_change
        plan = json.loads(Path('config/issuer_headline_v2.json').read_text())
        def change(title):
            return target_change(plan, 'PFE', title)
        self.assertEqual(change('Bank Adjusts Price Target on Pfizer to $24 From $28'), 'down')
        self.assertEqual(change('Bank Raises Pfizer Price Target'), 'up')
        self.assertEqual(change('Bank Adjusts Pfizer Price Target to $1,010.25 From $999'), 'up')
        for title in ('Bank Adjusts Pfizer Price Target', 'Bank Raises Pfizer Price Target to $20 from $21',
                      'Bank Adjusts Pfizer Price Target to $20 from $20', 'Bank Raises Pfizer Price Target?',
                      'Pfizer Raises Apple Price Target', 'Bank May Raise Pfizer Price Target'):
            self.assertIsNone(change(title))

    def test_delayed_target_is_separate_and_never_backfilled(self):
        now = parse_timestamp('2026-12-16T18:00:00Z')
        broker, news, market = Mock(), Mock(), Mock()
        broker.calendar.return_value = [dict(date=d,open='09:30',close='16:00')
                                        for d in ('2026-12-16','2026-12-17')]
        row = dict(id=1, headline='Bank Reduces Pfizer Price Target', symbols=['PFE'],
                   created_at=(now-timedelta(hours=6)).isoformat(), url='https://example.org/a')
        late = dict(row,id=2,symbols=['UPS'],headline='Bank Raises UPS Price Target',
                    created_at=(now-timedelta(hours=6,seconds=1)).isoformat())
        news._get.return_value = dict(news=[row,late])
        with TemporaryDirectory() as tmp, patch('finance_ai.tagged_news.utc_now',return_value=now), patch(
                'finance_ai.headline_study.utc_now',return_value=now):
            def check():
                return refresh(Path.cwd(),Path(tmp)/'db',broker,news,market)
            first = check()
            self.assertEqual(first['timely'],0)
            self.assertEqual([r['cohort'] for r in first['study']],['target down (delayed)'])
            late['created_at'] = now.isoformat()
            self.assertEqual(check()['study'],first['study'])
            market.daily_bars.assert_not_called()

    def test_annual_guidance_requires_direct_financial_revision(self):
        from finance_ai.headline_study import annual_guidance
        plan = {'names':{'PFE':['Pfizer']}}
        def classify(title):
            return annual_guidance(plan,'PFE',title)
        self.assertEqual(classify('Pfizer Reports Third-Quarter 2026 Financial Results and Raises Full-Year Guidance'),'up')
        self.assertEqual(classify('Pfizer Cuts Fiscal 2027 EPS Forecast'),'down')
        for title in ('Pfizer May Raise Annual Guidance','Pfizer Raises Annual Guidance?',
                      'Pfizer Raises Annual Guidance But Cuts Earnings Forecast',
                      'Bank Raises Annual Outlook for Pfizer','Pfizer Raises Quarterly Revenue Guidance',
                      'Pfizer Issues Full-Year Outlook','Pfizer Raises Annual Production Forecast'):
            self.assertIsNone(classify(title))

    def test_guidance_delay_suppression_and_reversal(self):
        now = parse_timestamp('2026-12-16T18:00:00Z')
        broker, news, market = Mock(), Mock(), Mock()
        broker.calendar.return_value = [dict(date=d,open='09:30',close='16:00')
                                        for d in ('2026-12-17','2026-12-18','2026-12-21')]
        with TemporaryDirectory() as tmp, patch('finance_ai.tagged_news.utc_now') as seen, patch(
                'finance_ai.headline_study.utc_now') as clock:
            def check(index, verb):
                stamp = now + timedelta(days=index)
                seen.return_value = clock.return_value = stamp
                news._get.return_value = dict(news=[dict(id=index+1,headline=f'Pfizer {verb} Full-Year Outlook',
                    symbols=['PFE'],created_at=(stamp-timedelta(hours=2)).isoformat(),url='https://example.org/a')])
                return {r['cohort']:r for r in refresh(Path.cwd(),Path(tmp)/'db',broker,news,market)['study']}
            first = check(0,'Raises')
            self.assertEqual(set(first),{'guidance up (delayed)'})
            self.assertEqual(check(1,'Raises')['guidance up (delayed)']['calls'],1)
            self.assertEqual(check(2,'Cuts')['guidance down (delayed)']['calls'],1)

    def test_news_failure_preserves_local_capture_and_pricing(self):
        import sqlite3
        import json
        broker, news, market = Mock(), Mock(), Mock()
        broker.calendar.return_value = [dict(date='2026-12-17',open='09:30',close='16:00')]
        news._get.side_effect = TimeoutError('private details')
        market.daily_bars.side_effect = lambda s,d,end:[dict(t=d+'T05:00:00Z',o=100,c=103 if s=='AMD' else 100)]
        with TemporaryDirectory() as tmp, patch('finance_ai.headline_study.utc_now') as clock:
            path = Path(tmp)/'events.db'
            path.with_name('ownership_tickers.json').write_text(json.dumps({'0':dict(cik_str=42,ticker='AMD')}))
            src = sqlite3.connect(path)
            src.executescript("""CREATE TABLE events(id,canonical_url,provider);
                CREATE TABLE event_versions(id,event_id,title,retrieved_at,published_at,version,authority);""")
            def run(stamp):
                clock.return_value = parse_timestamp(stamp)
                return refresh(Path.cwd(),path,broker,news,market)
            self.assertEqual(run('2026-12-17T12:00:00Z')['ownership_calls'],0)
            src.executescript("""INSERT INTO events VALUES
                (1,'https://www.sec.gov/Archives/edgar/data/42/000000001226000001/0000000012-26-000001-index.htm','SEC');
                INSERT INTO event_versions VALUES (1,1,'SCHEDULE 13D - Company (0000000042) (Subject)',
                '2026-12-17T12:02:00Z','2026-12-17T12:01:00Z',1,'primary_official');""")
            src.close()
            with patch('finance_ai.headline_study.capture',side_effect=ValueError('private details')):
                first = run('2026-12-17T12:03:00Z')
            self.assertEqual(first['ownership_calls'],1)
            self.assertEqual(first['local_errors'],{'statement_calls':'ValueError'})
            self.assertEqual(first['error'],'TimeoutError')
            self.assertNotIn('private details',str(first))
            self.assertEqual(first['study'][0]['scored'],0)
            final = run('2026-12-17T22:03:00Z')
            self.assertEqual(final['ownership_calls'],0)
            self.assertEqual(final['study'][0]['scored'],1)
            self.assertAlmostEqual(final['study'][0]['mean_excess'],1.03*.999/1.001-1)

    def test_sector_gap_uses_original_stock_and_retries_independently(self):
        import json
        import sqlite3
        from finance_ai.headline_study import SECTORS, initialize, price_sector, active_policies, scorecard
        from finance_ai.tagged_news import archive_path
        plan = json.loads(Path('config/issuer_headline_v2.json').read_text())
        self.assertEqual(set(plan['issuers']),set(SECTORS))
        policies = active_policies(plan)
        market = Mock()
        now = parse_timestamp('2026-12-17T21:16:00Z')
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'events'
            db = sqlite3.connect(archive_path(path))
            db.row_factory = sqlite3.Row
            initialize(db)
            with db:
                db.execute("""INSERT INTO headline_calls(policy,article,symbol,cohort,session,closing,excess,evidence)
                    VALUES (?,'1','AMD','comparison','2026-12-17','2026-12-17T21:00:00Z',.01,?)""",
                    (policies[0],json.dumps(dict(bars={'AMD':dict(o=100,c=102)}))))
            market.daily_bars.side_effect = [[],[dict(t='2026-12-17T05:00:00Z',o=100,c=103)]]
            self.assertIsNone(price_sector(db,policies,market,now-timedelta(seconds=1)))
            self.assertEqual(price_sector(db,policies,market,now)['status'],'missing')
            first = scorecard(Path.cwd(),path)[0]
            self.assertEqual((first['scored'],first['sector_n'],first['mean_excess']),(1,0,.01))
            self.assertEqual(price_sector(db,policies,market,now)['fund'],'XLK')
            self.assertIsNone(price_sector(db,policies,market,now))
            result = scorecard(Path.cwd(),path)[0]
            self.assertEqual(result['sector_n'],1)
            self.assertAlmostEqual(result['sector_mean'],1.02*.999/1.001-1.03)
            self.assertEqual([c.args[0] for c in market.daily_bars.call_args_list],['XLK','XLK'])
            db.close()


class CoverageScoreTests(TestCase):
    def test_partial_day_does_not_enter_complete_mean_until_retry_succeeds(self):
        from contextlib import closing
        import sqlite3
        from finance_ai.headline_study import initialize, scorecard, archive_path, DOE
        root = Path(__file__).resolve().parents[1]
        with TemporaryDirectory() as folder:
            path = Path(folder)/'ledger'
            with closing(sqlite3.connect(archive_path(path))) as db:
                initialize(db)
                db.executemany("""INSERT INTO headline_calls
                    (policy,article,cohort,session,excess,attempts)
                    VALUES (?,?,'test',?,?,?)""",[
                    (DOE,'a','2026-12-15',-.02,0),
                    (DOE,'b','2026-12-16',.10,0),
                    (DOE,'c','2026-12-16',None,1),
                    (DOE,'d','2026-12-17',None,0),
                    (DOE,'e','duplicate',None,0)])
                db.commit()
                row, = scorecard(root,path)
                self.assertEqual((row['calls'],row['retries'],row['partial_days'],row['complete_days']),(4,1,1,1))
                self.assertAlmostEqual(row['daily_excess'],.04)
                self.assertAlmostEqual(row['complete_excess'],-.02)
                self.assertIsNone(row['without_best_day'])
                self.assertEqual(row['winning_days'], 0)
                db.execute("UPDATE headline_calls SET excess=-.10 WHERE article='c'")
                db.commit()
                row, = scorecard(root,path)
                self.assertEqual((row['partial_days'],row['complete_days'],row['retries']),(0,2,0))
                self.assertAlmostEqual(row['complete_excess'],-.01)
                self.assertAlmostEqual(row['without_best_day'], -.02)
                self.assertEqual(row['winning_days'], 0)
                self.assertAlmostEqual(row['daily_excess'],row['complete_excess'])

                db.execute("UPDATE headline_calls SET excess=.10 WHERE article IN ('c','d')")
                db.commit()
                row, = scorecard(root,path)
                self.assertEqual(row['winning_days'], 2)
                self.assertAlmostEqual(row['without_best_day'], .04)

    def test_sector_and_peer_comparisons_use_complete_disjoint_days(self):
        import sqlite3
        from contextlib import closing
        from finance_ai.headline_study import initialize, matched_sectors, digest
        with closing(sqlite3.connect(':memory:')) as db:
            initialize(db)
            for policy, article, day, symbol, excess, gap in [
                ('signal','1','a','AMD',.04,.02), ('signal','2','a','MSFT',.02,.01),
                ('signal','3','b','AMD',-.01,-.01), ('signal','4','c','AMD',.30,None),
                ('signal','5','c','MSFT',.10,.02),
                (digest({}),'6','a','AMD',.04,None), (digest({}),'7','a','KO',-.01,None),
                (digest({}),'8','b','KO',None,None), (digest({}),'9','b','PEP',.01,None)]:
                db.execute("INSERT INTO headline_calls(policy,article,session,symbol,excess,cohort) VALUES(?,?,?,?,?,?)",
                           (policy,article,day,symbol,excess,'up' if policy=='signal' else 'comparison'))
                if gap is not None:
                    db.execute("INSERT INTO headline_sector(policy,article,fund,gap) VALUES(?,?,'XLK',?)",
                               (policy,article,gap))
            r = matched_sectors(db, {}, 'signal', 'up')
            self.assertEqual((r['paired_days'],r['peer_days'],r['overlaps']), (2,1,1))
            self.assertAlmostEqual(r['paired_spy'],.01)
            self.assertAlmostEqual(r['paired_sector'],.0025)
            self.assertAlmostEqual(r['sector_without_best'],-.01)
            self.assertAlmostEqual(r['peer_gap'],.04)
