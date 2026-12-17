import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'deploy/private'))
try:
    import watcher_snapshot as snapshot
finally:
    sys.path.pop(0)


class SnapshotTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for folder in (*snapshot.RULES,'official-review'):
            (self.root/'research_runs'/folder).mkdir(parents=True)
        db = sqlite3.connect(self.root/snapshot.DB)
        db.executescript('CREATE TABLE stories(id); CREATE TABLE polls(id);')
        db.close()

    def write(self,name,value):
        (self.root/'research_runs'/name).write_text(json.dumps(dict(payload=value,sha=snapshot.digest(value))))

    @patch.object(snapshot,'verify_forward')
    def test_rehashed_wrong_link(self,verify):
        call = dict(day='2026-12-17')
        self.write('afternoon-breadth-v1/2026-12-17.json',call)
        name = 'afternoon-breadth-v1/2026-12-17.score.json'
        self.write(name,dict(registration=snapshot.digest(call)))
        self.assertEqual(len(snapshot.inspect(self.root)['hashes']),3)
        self.write(name,dict(registration='other'))
        with self.assertRaisesRegex(ValueError,'Afternoon score mismatch'):
            snapshot.inspect(self.root)

    @patch.object(snapshot,'verify_forward')
    def test_orphan(self,verify):
        key = '1'*64
        self.write('official-attention-v1/score-'+key+'.json',dict(registration=key))
        with self.assertRaisesRegex(ValueError,'Orphan'):
            snapshot.inspect(self.root)
