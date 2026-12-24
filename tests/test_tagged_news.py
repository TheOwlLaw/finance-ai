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

    def test_recovery_after_partial_page_keeps_original_boundary(self):
        with TemporaryDirectory() as directory, patch('finance_ai.tagged_news.utc_now',
                return_value=parse_timestamp('2026-12-16T01:00:00Z')):
            db = Path(directory)/'test.sqlite3'
            market = Mock()
            def page(i,token=None):
                row = dict(id=i,headline='News',url='https://example.org/a',symbols=['A'],
                           created_at='2026-12-16T00:44:00Z',updated_at='2026-12-16T00:58:00Z')
                return dict(news=[row],next_page_token=token)
            market._get.side_effect = [page(1),page(3,'a+b'),TimeoutError(),page(3,'b'),page(2,'c'),
                                       page(1,'d'),page(3,'e')]
            self.assertEqual(collect(market,{'A'},db)['coverage'],'end')
            partial = collect(market,{'A'},db)
            self.assertEqual((partial['coverage'],partial['new']),('fetch_failed',1))
            self.assertIn('page_token=a%2Bb',market._get.call_args.args[0])
            recovered = collect(market,{'A'},db)
            self.assertEqual((recovered['coverage'],recovered['pages'],recovered['new']),('overlap',3,1))
            self.assertEqual(collect(market,{'A'},db)['pages'],1)
            self.assertEqual(len(latest(db)),3)
            self.assertFalse(any(r['timely'] for r in latest(db)))

    def test_bounded_pages(self):
        with TemporaryDirectory() as directory:
            db = Path(directory)/'test.sqlite3'
            for tokens,reason in [(['a','b','c'],'page_limit'),(['a','a'],'repeated_token')]:
                market = Mock()
                market._get.side_effect = [dict(news=[],next_page_token=t) for t in tokens]
                result = collect(market,{'A'},db)
                self.assertEqual((result['coverage'],result['status']),(reason,'partial'))
                self.assertEqual(market._get.call_count,len(tokens))

    def test_overnight_recovery_does_not_backdate_predictions(self):
        now = parse_timestamp("2026-12-22T15:02:00Z")
        with TemporaryDirectory() as directory, patch("finance_ai.tagged_news.utc_now", return_value=now):
            db = Path(directory)/"test.sqlite3"
            market = Mock()

            def story(i, stamp):
                return dict(id=i+1, headline="Test", url="https://example.org/a", symbols=["DIS"],
                            created_at=stamp, updated_at=stamp)

            market._get.side_effect = [
                dict(news=[story(i, "2026-12-21T02:01:46Z") for i in range(50)], next_page_token="a"),
                dict(news=[story(50, "2026-12-21T02:01:42Z"), story(51, "2026-12-21T02:01:25Z")]),
                dict(news=[story(52, "2026-12-18T02:01:25Z")], next_page_token="b")]
            result = collect(market, {"DIS"}, db)
            self.assertEqual((result["new"], result["pages"], result["timely"]), (52, 2, 0))
            self.assertTrue(all(row["observed"] == now.isoformat() for row in latest(db)))
            self.assertEqual(collect(market, {"DIS"}, db)["coverage"], "age_limit")
