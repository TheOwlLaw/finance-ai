from tempfile import TemporaryDirectory
from unittest import TestCase
from finance_ai.doe_financing import collect, recent, extract, SITE

PAGE = """<h1>Loan</h1><time datetime="2026-12-16T17:29:11Z"></time>
<p>The conditional loan commitment of up to <b>$4.3 billion</b> supports expansion.</p>"""


class FinancingTests(TestCase):
    def test_terms(self):
        self.assertEqual(extract(PAGE)[2:4],('$4.3 billion','Conditional, Upper limit'))
        self.assertIn('Multiple amounts',extract(PAGE.replace('expansion','$2 million'))[3])
        with self.assertRaises(ValueError):
            extract(PAGE.replace('loan','donation'))

    def test_revisions_preserve_first_receipt(self):
        page = PAGE
        def download(url,*args,**kwargs):
            if url == SITE+'/newsroom':
                return b'<a href="/articles/new-loan-release"><a href="https://other.com/articles/new-loan-x">'
            self.assertEqual(url,SITE+'/articles/new-loan-release')
            return page.encode()
        with TemporaryDirectory() as root:
            self.assertEqual(collect(root,download),1)
            initial = recent(root)
            self.assertEqual(collect(root,download),0)
            self.assertEqual(recent(root),initial)
            page = PAGE.replace('4.3','4.1')
            self.assertEqual(collect(root,download),1)
            self.assertEqual(len(recent(root)),2)
            self.assertIn(initial[0],recent(root))

    def test_pilot_uses_registration_clock_and_pins_first_version(self):
        import sqlite3
        from pathlib import Path
        from unittest.mock import patch, Mock
        from finance_ai.doe_financing import capture_financing, POLICY
        from finance_ai.headline_study import initialize, initialize_stories, assign, measure
        from finance_ai.strategy_experiment import digest
        from finance_ai.timeutils import parse_timestamp
        from contextlib import closing
        with TemporaryDirectory() as root, closing(sqlite3.connect(':memory:')) as db:
            path = Path(root)/'events.db'
            db.row_factory = sqlite3.Row
            initialize(db)
            initialize_stories(db)
            def download(url,*args,**kwargs):
                return b'<a href="/articles/test-loan">' if url.endswith('/newsroom') else PAGE.encode()
            with patch('finance_ai.doe_financing.utc_now',return_value=parse_timestamp('2026-12-16T20:00:00Z')):
                collect(root,download)
            row = recent(root)[0]
            row.pop('observed')
            clock = lambda: parse_timestamp('2026-12-17T14:16:00Z')
            self.assertEqual(capture_financing(db,path,clock),0)
            with patch('finance_ai.doe_financing.REVIEWED',{digest(row):('TEST','pilot')}):
                for stamp in ('2026-12-16T19:00:00Z','2026-12-17T18:00:00Z'):
                    self.assertEqual(capture_financing(db,path,lambda:parse_timestamp(stamp)),0)
                self.assertEqual(capture_financing(db,path,clock),1)
                self.assertEqual(capture_financing(db,path,clock),0)
            assign(db,POLICY,[dict(date=d,open='09:30',close='16:00')
                              for d in ['2026-12-17','2026-12-18']])
            call = db.execute('SELECT * FROM headline_calls').fetchone()
            self.assertEqual(call['session'],'2026-12-18')
            market = Mock()
            self.assertIsNone(measure(call,market,clock()))
            market.daily_bars.assert_not_called()
