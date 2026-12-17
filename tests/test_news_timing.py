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
