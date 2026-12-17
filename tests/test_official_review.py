from unittest import TestCase
from finance_ai.official_review import review


class ReviewTests(TestCase):
    def test_mentions_have_no_direction(self):
        item = review("Trump's investment team sold Apple and bought Intel - News")
        self.assertEqual(item, dict(category='Investment team', mentions=['Apple', 'Intel']))
        self.assertEqual(review('Trump bought Nvidia and Palantir - Oracle')['mentions'],
                         ['Nvidia', 'Palantir'])

    def test_context(self):
        self.assertIsNone(review("Trump's nominee bought Oracle shares"))
        self.assertIsNone(review('Trump bought Apple?'))
        self.assertEqual(review('Tracking Trump stock trades')['category'], 'Trading coverage')

    def test_repeated_and_out_of_order(self):
        from tempfile import TemporaryDirectory
        from contextlib import closing
        from finance_ai.official_watch import Path, sqlite3, record, recent
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'test.sqlite3'
            with closing(sqlite3.connect(path)) as db:
                for stamp in ['02','01','03','03']:
                    record(db, dict(observed=stamp, scanned=1, review=[dict(url='link', title=stamp)]))
                self.assertEqual(db.execute('SELECT last_seen FROM stories').fetchone()[0], '03')
            self.assertEqual(recent(path), ('03',[dict(url='link', title='01', observed='01')]))
