from contextlib import nullcontext
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from finance_ai.providers.feeds import fetch_bytes
from finance_ai.service import ObserverService


class PollingTests(unittest.TestCase):
    def test_schedule_refresh_does_not_skip_headlines(self):
        source = Mock(polling_seconds=60, metadata={})
        source.name = 'test'
        source.fetch.return_value = []
        source.fetch_schedule.side_effect = [TimeoutError(), [], ['release'], ['refresh'], ['forced']]
        database = Mock()
        database.ingestion_session.side_effect = nullcontext
        database.store_scheduled_releases.return_value = 1
        database.refresh_decision_analytics.return_value = {'traces': 0, 'new_shadows': 0}
        service = ObserverService(database, [source], Mock())
        with patch.object(service, 'capture_due_reactions', return_value=0), patch(
                'finance_ai.service.time.monotonic', return_value=100) as clock:
            for _ in range(3):
                service.run_once(force=False)
            clock.return_value = 999
            service.run_once(force=False)
            self.assertEqual(source.fetch_schedule.call_count, 3)
            clock.return_value = 1000
            service.run_once(force=False)
            service.run_once(force=True)
        self.assertEqual(source.fetch_schedule.call_count, 5)
        self.assertEqual(source.fetch.call_count, 6)
        self.assertEqual(database.ingestion_session.call_count, 6)

    def test_feed_retry_budget(self):
        for code, expected in [(404, 1), (429, 1), (408, 3), (503, 3)]:
            error = HTTPError('https://example.org', code, 'test', {}, None)
            with self.subTest(code=code), patch('urllib.request.urlopen', side_effect=error) as request, patch(
                    'finance_ai.providers.feeds.time.sleep'):
                with self.assertRaises(HTTPError):
                    fetch_bytes('https://example.org', 'test')
                self.assertEqual(request.call_count, expected)
