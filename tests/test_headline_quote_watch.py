import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase

from finance_ai.headline_quote_watch import digest, schedule
from finance_ai.timeutils import parse_timestamp


class WatchTests(TestCase):
    def test_catch_up_and_conflicts(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.execute('CREATE TABLE headline_calls(session,policy,article,symbol,cohort,recorded)')
        day = '2026-12-17'
        row = dict(policy='eligible',article='a',symbol='V',cohort='comparison',recorded='before')
        for session in (day,'duplicate',None):
            db.execute('INSERT INTO headline_calls VALUES (?,?,?,?,?,?)',(session,*row.values()))
        with TemporaryDirectory() as folder:
            root = Path(folder)
            def run(at):
                return schedule(db,['eligible'],root,parse_timestamp(at))
            self.assertEqual(run(day+'T15:45:59Z')['waiting'],[day])
            self.assertEqual(run(day+'T15:46:00Z')['pending'],[day])
            later = '2026-12-18T19:30:00Z'
            self.assertEqual(run(later)['pending'],[day])
            data = dict(day=day,rows=[row],checks={'V':{}})
            path = root / (day+'.json')
            path.write_text(json.dumps(dict(payload=data,sha=digest(data))))
            self.assertEqual(run(later)['verified'],[day])
            db.execute("UPDATE headline_calls SET symbol='WMT'")
            self.assertEqual(run(later)['conflicts'],[day])
            path.write_text('broken')
            self.assertEqual(run(later)['conflicts'],[day])
            self.assertEqual(run(later)['pending'],[])
