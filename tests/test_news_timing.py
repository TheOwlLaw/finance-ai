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
