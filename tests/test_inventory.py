from datetime import date, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from finance_ai.inventory import InventoryRefresh, summarize
from finance_ai.timeutils import parse_timestamp


class InventoryTests(TestCase):
    def setUp(self):
        self.now = parse_timestamp('2026-12-09T15:31:00Z')
        rows = []
        for year in range(2021,2027):
            day = date(year,12,4)
            for stamp, value in ((day-timedelta(days=7),400000),(day,400000+1000*(year-2020))):
                rows.append(dict(date=stamp.isoformat(),value=value,suppression_flag=None))
        self.payload = dict(metadata=dict(release_date='2026-12-09',release_time='10:30 am',
                                         time_period=dict(end_date='2026-12-04')),
                            data={'U.S.':dict(sourcekey='WCESTUS1',units='thousand barrels',time_series=rows)})

    def test_seasonal_median_and_release_boundary(self):
        result = summarize(self.payload,self.now)
        self.assertEqual((result['change'],result['seasonal'],result['deviation']),(6,3,3))
        with self.assertRaises(ValueError):
            summarize(self.payload,self.now-timedelta(minutes=2))
        self.payload['data']['U.S.']['time_series'][0]['suppression_flag']='--'
        with self.assertRaises(ValueError):
            summarize(self.payload,self.now)

    def test_revision_preserves_first_snapshot(self):
        with TemporaryDirectory() as root, patch('finance_ai.inventory.fetch_bytes') as fetch, patch(
                'finance_ai.inventory.utc_now',return_value=self.now) as clock:
            watch = InventoryRefresh(Path(root),'test')
            fetch.return_value = json.dumps(self.payload)
            first = watch()
            self.assertEqual(watch(),first)
            fetch.assert_called_once()
            watch.next_check = 0
            clock.return_value += timedelta(days=10)
            self.payload['data']['U.S.']['time_series'][-1]['value'] += 1000
            fetch.return_value = json.dumps(self.payload)
            update = watch()
            self.assertTrue(update['revised'])
            self.assertEqual(update['status'],'stale')
            self.assertEqual(update['first_seen'],first['first_seen'])
            self.assertEqual(update['change'],7)
