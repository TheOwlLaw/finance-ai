from datetime import datetime, timezone, timedelta
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError

from finance_ai.providers.news import NewsCooldown, news_sources, retry_seconds

RSS = b'<rss><channel><item><title>Example news</title><link>https://example.org/a</link></item></channel></rss>'
DOC = b'{"articles":[{"url":"https://example.org/b","title":"Example"}]}'
NOW = datetime(2026,12,17,tzinfo=timezone.utc)


def limited(seconds):
    return HTTPError('https://example.org',429,'rate limit',{'Retry-After':seconds},None)


class NewsTimingTests(TestCase):
    def test_uses_receipt_time_for_both_transports(self):
        source = news_sources('test')[0]
        with patch('finance_ai.providers.news.utc_now',return_value=NOW) as clock:
            def fetch(*args,**kwargs):
                clock.return_value += timedelta(seconds=5)
                return next(payloads)
            payloads = iter([DOC,b'{"error":"unavailable"}',RSS])
            with patch('finance_ai.providers.news.fetch_bytes',side_effect=fetch):
                self.assertEqual(source.fetch()[0].retrieved_at,NOW+timedelta(seconds=5))
                self.assertEqual(source.fetch()[0].retrieved_at,NOW+timedelta(seconds=15))

    def test_same_host_waits_while_other_host_remains_available(self):
        a,b = news_sources('test')
        with patch('finance_ai.providers.news.monotonic',return_value=100) as tick, patch(
                'finance_ai.providers.news.fetch_bytes',side_effect=[limited('120'),RSS,RSS,DOC]) as fetch:
            a.fetch()
            tick.return_value = 219
            self.assertEqual(b.fetch()[0].source_metadata['primary_error'],'NewsCooldown')
            self.assertEqual(fetch.call_count,3)
            tick.return_value = 220
            self.assertEqual(a.fetch()[0].canonical_url,'https://example.org/b')
            self.assertEqual(fetch.call_count,4)

    def test_both_throttled_does_not_fake_success(self):
        a,b = news_sources('test')
        with patch('finance_ai.providers.news.fetch_bytes',side_effect=[limited('60'),limited('90')]) as fetch:
            with self.assertRaises(HTTPError):
                a.fetch()
            with self.assertRaises(NewsCooldown):
                b.fetch()
            self.assertEqual(fetch.call_count,2)

    def test_http_date_and_fallback(self):
        with patch('finance_ai.providers.news.utc_now',return_value=NOW):
            self.assertEqual(retry_seconds('Thu, 17 Dec 2026 00:02:00 GMT'),120)
        self.assertEqual(retry_seconds('invalid'),60)
        self.assertEqual(retry_seconds(None),60)

    def test_statement_search_alternates_without_extra_calls(self):
        from urllib.parse import parse_qs,urlsplit
        _,source = news_sources('test')
        with patch('finance_ai.providers.news.monotonic',return_value=100) as tick, patch(
                'finance_ai.providers.news.fetch_bytes',return_value=DOC) as fetch:
            for t,query in [(100,source.query),(399,source.query),(400,source.targeted),
                            (460,source.query),(700,source.targeted)]:
                tick.return_value = t
                row = source.fetch()[0]
                self.assertEqual(row.provider,'Market-Moving Statements')
                self.assertEqual(row.source_metadata['query'],query)
                self.assertEqual(parse_qs(urlsplit(fetch.call_args.args[0]).query)['query'],[query])
            self.assertEqual(fetch.call_count,5)

    def test_targeted_fallback_obeys_shared_cooldown(self):
        a,b = news_sources('test')
        b.next_targeted = 0
        with patch('finance_ai.providers.news.monotonic',return_value=100), patch(
                'finance_ai.providers.news.fetch_bytes',side_effect=[limited('120'),RSS,RSS]) as fetch:
            a.fetch()
            row = b.fetch()[0]
            self.assertEqual(row.source_metadata['primary_error'],'NewsCooldown')
            self.assertEqual(row.source_metadata['query'],b.targeted)
            from urllib.parse import parse_qs, urlsplit
            actual = parse_qs(urlsplit(fetch.call_args.args[0]).query)['q'][0]
            self.assertEqual(actual,b.targeted.replace(' sourcelang:english','')+' when:6h')
            self.assertEqual(row.source_metadata['rss_query'],actual)
            self.assertNotIn('when%3A',fetch.call_args_list[1].args[0])
            self.assertEqual(fetch.call_count,3)

    def test_network_timeout_shared_only_until_retry(self):
        from urllib.error import URLError
        a,b = news_sources('test')
        with patch('finance_ai.providers.news.monotonic',return_value=10) as tick, patch(
                'finance_ai.providers.news.fetch_bytes',side_effect=[URLError(TimeoutError()),RSS,RSS,DOC]) as fetch:
            self.assertEqual(a.fetch()[0].source_metadata['primary_error'],'URLError')
            tick.return_value = 129
            b.next_targeted = 0
            row = b.fetch()[0]
            self.assertEqual(row.source_metadata['primary_error'],'NewsCooldown')
            self.assertEqual(row.source_metadata['query'],b.targeted)
            tick.return_value = 130
            self.assertEqual(a.fetch()[0].canonical_url,'https://example.org/b')
            self.assertEqual(fetch.call_count,4)

    def test_no_network_delay_when_backup_empty_or_down(self):
        for backup in [TimeoutError(), b'<rss><channel></channel></rss>']:
            a,b = news_sources('test')
            with patch('finance_ai.providers.news.fetch_bytes',side_effect=[TimeoutError(),backup,DOC]):
                if isinstance(backup,Exception):
                    with self.assertRaises(TimeoutError):
                        a.fetch()
                else:
                    self.assertEqual(a.fetch(),[])
                self.assertEqual(b.fetch()[0].canonical_url,'https://example.org/b')

    def test_http_errors_do_not_replace_server_delay(self):
        a,b = news_sources('test')
        with patch('finance_ai.providers.news.monotonic',return_value=100) as tick, patch(
                'finance_ai.providers.news.fetch_bytes',side_effect=[limited('15'),RSS,DOC]):
            a.fetch()
            tick.return_value = 115
            self.assertEqual(b.fetch()[0].canonical_url,'https://example.org/b')

    def test_purchase_search_waits_for_available_poll(self):
        _,source = news_sources('test')
        with patch('finance_ai.providers.news.monotonic',return_value=0) as tick, patch(
                'finance_ai.providers.news.fetch_bytes',side_effect=[DOC,DOC,TimeoutError(),RSS,DOC]) as fetch:
            source.fetch()
            tick.return_value = 600
            self.assertEqual(source.fetch()[0].source_metadata['query'],source.targeted)
            tick.return_value = 660
            self.assertIn('when:1d',source.fetch()[0].source_metadata['rss_query'])
            tick.return_value = 800
            self.assertEqual(source.fetch()[0].source_metadata['query'],source.query)
            self.assertEqual(fetch.call_count,5)

    def test_scheduled_feeds_rotate_across_restarts_without_faking_success(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from finance_ai.storage import Database
        from finance_ai.service import ObserverService
        with TemporaryDirectory() as directory, patch('finance_ai.service.utc_now',return_value=NOW) as tick:
            db = Database(Path(directory)/'test.db')
            db.initialize()
            a,b = news_sources('test')
            def cycle():
                ObserverService(db,[a,b],None).run_once(force=False)
            with patch.object(a,'fetch',side_effect=[TimeoutError(),[]]) as first, patch.object(b,'fetch',return_value=[]) as second:
                cycle()
                self.assertFalse(db.providers_healthy())
                tick.return_value=NOW+timedelta(seconds=59)
                cycle()
                second.assert_not_called()
                tick.return_value=NOW+timedelta(seconds=60)
                cycle()
                self.assertFalse(db.providers_healthy())
                self.assertEqual(second.call_count,1)
                tick.return_value=NOW+timedelta(seconds=120)
                cycle()
                self.assertTrue(db.providers_healthy())
                self.assertEqual(first.call_count,2)
                self.assertEqual(second.call_count,1)

    def test_slow_cycles_share_slots_and_record_empty_and_failed_searches(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from finance_ai.storage import Database
        from finance_ai.service import ObserverService
        from finance_ai.official_statements import search_history
        with TemporaryDirectory() as directory, patch('finance_ai.providers.news.monotonic') as tick:
            db=Database(Path(directory)/'test.db')
            db.initialize()
            _,source=news_sources('test')
            service=ObserverService(db,[source],None)
            with patch('finance_ai.providers.news.GdeltNewsAdapter.fetch',
                       side_effect=[[],[],[],[],[],TimeoutError()]):
                for i in range(6):
                    tick.return_value=600*i
                    service.run_once()
            with db.connect() as c:
                kinds=[r[0] for r in c.execute('SELECT search_kind FROM ingestion_runs ORDER BY id')]
            self.assertEqual(kinds,['general','endorsement','purchase']*2)
            rows={r['search_kind']:r for r in search_history(db.path)}
            self.assertEqual(rows['purchase']['status'],'error')
            self.assertTrue(rows['purchase']['last_ok'])
            self.assertEqual(rows['endorsement']['records_seen'],0)

    def test_restart_preserves_overdue_purchase(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from finance_ai.storage import Database
        with TemporaryDirectory() as directory:
            db=Database(Path(directory)/'test.db')
            db.initialize()
            _,source=news_sources('test')
            for minutes,kind in [(12,'general'),(6,'general'),(2,'endorsement')]:
                when=NOW-timedelta(minutes=minutes)
                with patch('finance_ai.storage.utc_now',return_value=when):
                    db.finish_ingestion(db.start_ingestion(source.name,when),'ok',0,0,search_kind=kind)
            with patch('finance_ai.providers.news.utc_now',return_value=NOW), patch(
                    'finance_ai.providers.news.fetch_bytes',return_value=DOC):
                source.restore_schedule(db)
                self.assertEqual(source.fetch()[0].source_metadata['query'],source.purchases)

    def test_isolated_failure_gets_one_recovery_slot_then_rotates(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from finance_ai.storage import Database
        from finance_ai.service import ObserverService
        with TemporaryDirectory() as directory, patch('finance_ai.service.utc_now',return_value=NOW) as tick:
            db=Database(Path(directory)/'test.db')
            db.initialize()
            a,b=news_sources('test')
            def cycle(seconds):
                tick.return_value=NOW+timedelta(seconds=seconds)
                ObserverService(db,[a,b],None).run_once(force=False)
            with patch.object(a,'fetch',side_effect=[[],TimeoutError(),TimeoutError(),[]]) as first, patch.object(
                    b,'fetch',return_value=[]) as second:
                for t in (0,60,120,179):
                    cycle(t)
                self.assertFalse(db.providers_healthy())
                self.assertEqual((first.call_count,second.call_count),(2,1))
                cycle(180)
                self.assertEqual((first.call_count,second.call_count),(3,1))
                self.assertFalse(db.providers_healthy())
                cycle(240)
                self.assertEqual((first.call_count,second.call_count),(3,2))
                self.assertFalse(db.providers_healthy())
                cycle(300)
                self.assertTrue(db.providers_healthy())

    def test_rate_limit_remains_binding_on_recovery_slot(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from finance_ai.storage import Database
        from finance_ai.service import ObserverService
        with TemporaryDirectory() as directory, patch('finance_ai.service.utc_now') as tick, patch(
                'finance_ai.providers.news.monotonic') as timer:
            db=Database(Path(directory)/'test.db')
            db.initialize()
            a,b=news_sources('test')
            service=ObserverService(db,[a,b],None)
            with patch('finance_ai.providers.news.fetch_bytes',
                       side_effect=[b'{"articles":[]}']*2+[limited('120'),limited('120')]+[b'{"articles":[]}']*2) as fetch:
                for t in (0,60,120,180,240,300):
                    tick.return_value=NOW+timedelta(seconds=t)
                    timer.return_value=t
                    service.run_once(force=False)
                    if t==180:
                        self.assertEqual(fetch.call_count,4)
                        self.assertFalse(db.providers_healthy())
                self.assertEqual(fetch.call_count,6)
                self.assertTrue(db.providers_healthy())

    def test_rss_selection_prefers_fresh_over_stale_without_future_priority(self):
        from types import SimpleNamespace
        from finance_ai.providers.news import rss_selection
        def item(seconds):
            return SimpleNamespace(retrieved_at=NOW,published_at=NOW-timedelta(seconds=seconds))
        stale = [item(21601+i) for i in range(75)]
        fresh = [item(900),item(0)]
        other = [item(21600),item(901)]
        rows = stale+[item(-1),SimpleNamespace(retrieved_at=NOW,published_at=None)]+other+fresh
        self.assertEqual(rss_selection(rows),fresh+other+stale[:71])
        self.assertEqual(rss_selection(other+fresh),other+fresh)


class RepeatedLimits(TestCase):
    def test_shared_backoff_and_success_reset(self):
        a, b = news_sources('test')
        with patch('finance_ai.providers.news.monotonic', return_value=100) as tick, patch(
                'finance_ai.providers.news.fetch_bytes',
                side_effect=[limited('15'), RSS, limited('15'), RSS, RSS, DOC, limited('15')]) as fetch:
            a.fetch()
            tick.return_value = 115
            b.fetch()
            tick.return_value = 234
            self.assertEqual(a.fetch()[0].source_metadata['primary_error'], 'NewsCooldown')
            self.assertEqual(fetch.call_count, 5)
            tick.return_value = 235
            a.fetch()
            with self.assertRaisesRegex(HTTPError, 'api.gdeltproject.org rate limited, retry after 15s'):
                b._download(b.source_url)

    def test_longer_server_instruction_preserved(self):
        a, b = news_sources('test')
        with patch('finance_ai.providers.news.monotonic', return_value=0) as tick, patch(
                'finance_ai.providers.news.fetch_bytes', side_effect=[limited('60'), limited('2000')]):
            with self.assertRaises(HTTPError):
                a._download(a.source_url)
            tick.return_value = 60
            with self.assertRaisesRegex(HTTPError, '2000s'):
                b._download(b.source_url)
            tick.return_value = 2059
            with self.assertRaises(NewsCooldown):
                a._download(a.source_url)
