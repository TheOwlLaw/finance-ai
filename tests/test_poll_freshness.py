from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from finance_ai.operations import operational_health
from finance_ai.service import ObserverService
from finance_ai.storage import Database
from finance_ai.timeutils import parse_timestamp, utc_now


class PollFreshnessTests(TestCase):
    def test_interruption_and_recovery(self):
        with TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / 'test.db')
            db.initialize()
            source = SimpleNamespace(name='test', polling_seconds=60, fetch=lambda: [])
            observer = ObserverService(db, [source], None)
            start = utc_now()

            def poll(begin, fetched, finished):
                self.assertTrue(db.provider_due('test', begin))
                with patch('finance_ai.service.utc_now', side_effect=[
                        begin, begin, fetched, finished] + [finished] * 20):
                    observer.run_once(force=False)
                return db.dashboard_rows()['health'][0]

            first = poll(start, start, start + timedelta(seconds=15))
            self.assertEqual(parse_timestamp(first['last_success_at']), start)
            for request, processing in [(0, 600), (601, 0), (1, -1)]:
                begin = start + timedelta(minutes=30)
                fetched = begin + timedelta(seconds=request)
                finished = fetched + timedelta(seconds=processing)
                row = poll(begin, fetched, finished)
                self.assertEqual(row['status'], 'degraded')
                self.assertFalse(operational_health(db)['providers_ok'])
                self.assertEqual(parse_timestamp(row['last_success_at']), start)
                self.assertTrue(db.provider_due('test', min(fetched, finished) + timedelta(seconds=60)))
                start = finished + timedelta(seconds=61)
                self.assertEqual(poll(start, start, start)['status'], 'ok')
                self.assertTrue(operational_health(db)['providers_ok'])
