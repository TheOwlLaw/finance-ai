from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from finance_ai.headline_study import initialize
from finance_ai.ownership_study import capture_ownership, symbols


class OwnershipTests(unittest.TestCase):
    def test_ambiguous(self):
        rows = [(1,'ABC'), (2,'ABC'), (3,'ZZ'), (3,'YY'), (4,'XYZ')]
        self.assertEqual(symbols({i:dict(cik_str=k,ticker=v) for i,(k,v) in enumerate(rows)}), {4:'XYZ'})

    def test_forward_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'test.db'
            path.with_name('ownership_tickers.json').write_text(json.dumps({'0':dict(cik_str=42,ticker='ABC')}))
            src = sqlite3.connect(path)
            db = sqlite3.connect(':memory:')
            initialize(db)
            db.execute('CREATE TABLE stories(article,version,observed,created,source,symbols,title,url,timely,updated)')
            src.executescript("""CREATE TABLE events(id,canonical_url,provider);
                CREATE TABLE event_versions(id,event_id,title,retrieved_at,published_at,version,authority);""")
            now = datetime.now(timezone.utc)
            def add(i, form='13D', who='Subject', cik=42, lag=0, accession=None):
                acc = f'0000000012-26-{accession or i:06d}'
                url = f'https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace("-","")}/{acc}-index.htm'
                title = f'SCHEDULE {form} - ACME (0000000042) ({who})'
                src.execute('INSERT INTO events VALUES (?,?,?)',(i,url,'SEC'))
                src.execute('INSERT INTO event_versions VALUES (?,?,?,?,?,?,?)',
                            (i,i,title,now.isoformat(),(now-timedelta(hours=lag)).isoformat(),1,'primary_official'))
                src.commit()
            add(1)
            self.assertEqual(capture_ownership(db,path,lambda:now),0)
            now += timedelta(minutes=1)
            add(2, accession=1)
            add(3, '13D/A')
            add(4, who='Filed by')
            add(5, cik=43)
            add(6, lag=7)
            add(7)
            add(8, '13G')
            self.assertEqual(capture_ownership(db,path,lambda:now),2)
            self.assertEqual(capture_ownership(db,path,lambda:now),0)
            self.assertEqual(db.execute('SELECT cohort FROM headline_calls ORDER BY cohort').fetchall(),
                             [('SEC 13D',),('SEC 13G',)])
            src.close()
            db.close()
