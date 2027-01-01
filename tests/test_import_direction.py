from unittest import TestCase

from finance_ai.import_direction import reading


class DirectionTests(TestCase):
    def test_first_month_only(self):
        def parse(sentence):
            return reading(('embargoed until 8:30 a.m. (ET) Tuesday, November 17, 2026 '
                            'U.S. IMPORT AND EXPORT PRICE INDEXES - OCTOBER 2026 '
                            + sentence).encode(),'2026-11-17')
        self.assertEqual(parse('U.S. import prices fell 0.4 percent in October, after rising.'),-.4)
        self.assertEqual(parse('Prices for U.S. imports ticked up 0.1 percent in October.'),.1)
        for text in ['U.S. import prices increased 0.4 percent over the 2 months from August.',
                     'U.S. import prices were unchanged in October after falling 0.2 percent in September.',
                     'U.S. import prices rose 1.1 percent in September.',
                     'Prices for U.S. exports rose 1.1 percent in October.']:
            self.assertIsNone(parse(text))

    def test_time_and_date_must_match(self):
        raw = (b'embargoed until 8:30 a.m. (ET) Thursday, December 17, 2026 '
               b'U.S. IMPORT AND EXPORT PRICE INDEXES - NOVEMBER 2026 '
               b'U.S. import prices rose 0.5 percent in November.')
        self.assertEqual(reading(raw,'2026-12-17'),.5)
        self.assertIsNone(reading(raw,'2026-12-16'))
        self.assertIsNone(reading(raw.replace(b'8:30',b'9:30'),'2026-12-17'))

    def test_first_local_reading_and_cutoff(self):
        import sqlite3
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from finance_ai.import_context import import_context
        from finance_ai.timeutils import parse_timestamp
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'db'
            db = sqlite3.connect(path)
            db.executescript("""CREATE TABLE events(id,provider);
                INSERT INTO events VALUES(1,'BLS');
                CREATE TABLE event_versions(id,event_id,authority,summary,retrieved_at,published_at);""")
            for i,(label,change) in enumerate([('Oct','+1.1'),('Oct','+1.2'),('Dec','+5.0'),('Nov','-0.3')]):
                stamp = f'2026-12-17T13:3{i}:00Z'
                summary = f'<span title="All imports, 1-month percent change, not seasonally adjusted">{change}% in {label} 2026</span>'
                db.execute("INSERT INTO event_versions VALUES (?,1,'primary_official',?,?,?)",(i,summary,stamp,stamp))
            db.commit()
            db.close()
            early = import_context(path,parse_timestamp('2026-12-17T13:32:00Z'))
            self.assertEqual((early['month'],early['change']),('Oct 2026',1.1))
            later = import_context(path,parse_timestamp('2026-12-17T13:33:00Z'))
            self.assertEqual((later['month'],later['change']),('Nov 2026',-.3))
