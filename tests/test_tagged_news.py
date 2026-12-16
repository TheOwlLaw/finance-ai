from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from finance_ai.tagged_news import collect, latest
from finance_ai.timeutils import parse_timestamp


class NewsTests(TestCase):
    def test_first_observation_revision_and_stale(self):
        with TemporaryDirectory() as directory, patch('finance_ai.tagged_news.utc_now',
                return_value=parse_timestamp('2026-12-16T01:00:00Z')):
            db = Path(directory)/'test.sqlite3'
            market = Mock()
            row = dict(id=1,headline='Company release',url='https://example.org/a',symbols=['A','OTHER'],
                       created_at='2026-12-16T00:45:00Z')
            market._get.return_value = dict(news=[row,dict(row,id=2,created_at=None),
                dict(row,id=3,created_at='2026-12-16T00:44:59Z'),dict(row,id=4,symbols=['OTHER']),
                dict(row,id=5,created_at='2026-12-16T01:00:01Z'),dict(row,id=6,url='javascript:test')])
            first = collect(market,{'A'},db)
            self.assertEqual((first['new'],first['timely'],first['skipped']),(4,1,2))
            self.assertEqual(collect(market,{'A'},db)['new'],0)
            row['headline']='Amended text'
            update = collect(market,{'A'},db)
            self.assertEqual((update['revisions'],update['timely']),(1,0))
            self.assertEqual(len(latest(db)),4)
            self.assertTrue(all(r['symbols']=='A' for r in latest(db)))
            self.assertIn('Amended text',[r['title'] for r in latest(db)])
