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

    @patch.object(snapshot,'verify_forward')
    def test_separate_purchase_archive(self,verify):
        out = self.root/'snapshot'
        (out/'research_runs').mkdir(parents=True)
        source = sqlite3.connect(self.root/snapshot.SUPPLEMENT)
        source.executescript('CREATE TABLE stories(id); CREATE TABLE polls(id); INSERT INTO polls VALUES(1);')
        source.close()
        snapshot.prepare(self.root,out)
        saved = json.loads((out/snapshot.MANIFEST).read_bytes())
        self.assertEqual(saved, snapshot.inspect(out))
        self.assertEqual(saved['counts'], [0,0])
        restored = sqlite3.connect(out/snapshot.SUPPLEMENT)
        self.assertEqual(restored.execute('SELECT id FROM polls').fetchall(), [(1,)])
        restored.execute('INSERT INTO polls VALUES(2)')
        restored.commit()
        restored.close()
        self.assertNotEqual(saved, snapshot.inspect(out))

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

    @patch.object(snapshot,'verify_forward')
    def test_array_link(self,verify):
        pin = snapshot.REGISTERED['research_runs/array-ownership-v1']
        self.write('array-quote-review/entry.json',dict(registration=pin,point={'passed':False}))
        report = dict(bars=dict(registration=pin),quotes=dict(entry={'passed':False}))
        self.write('array-quote-review/latest.json',report)
        snapshot.inspect(self.root)
        report['quotes']['entry']['passed'] = True
        self.write('array-quote-review/latest.json',report)
        with self.assertRaisesRegex(ValueError,'Array quote mismatch'):
            snapshot.inspect(self.root)

    @patch.object(snapshot,'verify_forward')
    def test_ownership_accession(self,verify):
        self.write('ownership-review/000110465926138496.json',
                   dict(url='https://www.sec.gov/Archives/edgar/data/1340677/000110465926138496/0001104659-26-138497-index.htm'))
        with self.assertRaisesRegex(ValueError,'Ownership accession mismatch'):
            snapshot.inspect(self.root)

    @patch.object(snapshot,'verify_forward')
    def test_close_cannot_reuse_noon(self,verify):
        (self.root/'research_runs/cross-market-shadow-v1').mkdir()
        self.write('cross-market-shadow-v1/2026-12-17.json',{})
        self.write('closing-checks/2026-12-17.json',
                   dict(result=dict(forecast=snapshot.digest({}),end='2026-12-18T12:00:00-05:00')))
        with self.assertRaisesRegex(ValueError,'Replay endpoint mismatch'):
            snapshot.inspect(self.root)
