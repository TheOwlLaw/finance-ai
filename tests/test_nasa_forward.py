from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase

from finance_ai.nasa_forward import capture, recipient
from finance_ai.headline_study import initialize, initialize_stories, assign
from finance_ai.timeutils import parse_timestamp


class NasaTests(TestCase):
    def test_attribution(self):
        direct = 'NASA has awarded a contract to Northrop Grumman Systems Corporation for a payload.'
        self.assertEqual(recipient(direct),'NOC')
        self.assertEqual(recipient("The first vendors to work with NASA's new mission are Rocket Lab and Impulse Space, the agency announced."),'RKLB')
        for text in ['If '+direct,direct+' '+direct,'NASA selected three companies including Viasat.',
                     'NASA selected Rocket Lab Partners to bid.','NASA selected Rocket Lab to bid?']:
            self.assertIsNone(recipient(text))

    def test_prospective_only(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'events.db'
            src = sqlite3.connect(path)
            db = sqlite3.connect(':memory:')
            db.row_factory = sqlite3.Row
            initialize(db)
            initialize_stories(db)
            src.executescript("""CREATE TABLE events(id,canonical_url,provider);
                CREATE TABLE event_versions(id,event_id,title,summary,retrieved_at,published_at,provider_time,version,authority);""")
            def add(i,url,pub,version=1):
                src.execute("INSERT INTO events VALUES (?,?,'NASA contracts')",(i,url))
                src.execute("""INSERT INTO event_versions VALUES (?,?,'NASA awards contract',
                    'NASA selected Rocket Lab to launch a satellite.',?,?,?,?, 'primary_official')""",
                    (i,i,'2026-12-17T13:00:00Z',pub,pub,version))
                src.commit()
            base = 'https://www.nasa.gov/news-release/'
            t = '2026-12-17T12:30:00Z'
            add(1,base+'old',t)
            self.assertEqual(capture(db,path,lambda:parse_timestamp('2026-12-17T12:00:00Z')),0)
            add(2,base+'new',t)
            add(3,base+'new/',t)
            add(4,base+'revised',t,2)
            add(5,base+'late','2026-12-17T11:30:00Z')
            add(6,'https://example.org/news-release/test',t)
            src.close()
            clock = lambda:parse_timestamp('2026-12-17T13:02:00Z')
            self.assertEqual(capture(db,path,clock),1)
            self.assertEqual(capture(db,path,clock),0)
            row, = db.execute('SELECT * FROM headline_calls')
            assign(db,row['policy'],[dict(date='2026-12-17',open='09:30',close='16:00')])
            self.assertEqual(tuple(db.execute('SELECT symbol,session FROM headline_calls').fetchone()),('RKLB','2026-12-17'))
            db.close()
