import importlib.util
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('forward_snapshot', Path(__file__).resolve().parents[1] / 'deploy/private/forward_snapshot.py')
snap = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(snap)


class ForwardSnapshotTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = root = Path(temp.name)
        self.dest = root / 'copy'
        for folder in ('data', *snap.FOLDERS):
            (root / folder).mkdir(parents=True)
        db = sqlite3.connect(root / snap.NEWS)
        db.executescript("""
            CREATE TABLE stories(article,version);
            CREATE TABLE headline_calls(article,version);
            INSERT INTO stories VALUES ('a','1');
            INSERT INTO headline_calls VALUES ('a','1');
        """)
        db.close()
        day = '2026-12-15'
        registrations = {}
        for folder in snap.REGISTERED:
            payload = dict(folder=folder,calendar=[dict(date=day)])
            registrations[folder] = snap.digest(payload)
            (root/folder/'registration.json').write_text(json.dumps(dict(payload=payload,sha=registrations[folder])))
        pins = patch.dict(snap.REGISTERED,registrations)
        pins.start()
        self.addCleanup(pins.stop)
        payload = dict(result=dict(day=day))
        sha = snap.digest(payload)
        (root / snap.MARKET / (day+'.json')).write_text(json.dumps(dict(payload=payload,sha=sha)))
        (root / snap.MARKET / (day+'.score.json')).write_text(json.dumps(dict(sha=sha,result=dict(status='measured'))))
        data = dict(forecast=sha)
        self.options = root / snap.OPTIONS / (day+'.json')
        self.options.write_text(json.dumps(dict(data=data,sha=snap.digest(data))))

    def test_registered_prices(self):
        first,second,*_ = snap.REGISTERED
        path = self.root/first/'2026-12-15.json'
        record = dict(registration=snap.REGISTERED[first],raw={},sha=snap.digest({}))
        path.write_text(json.dumps(record))
        self.assertEqual(snap.prepare(self.root,self.dest)['forward_prices'],1)
        self.assertEqual(snap.verify(self.dest)['registrations'],len(snap.REGISTERED))
        record['registration'] = snap.REGISTERED[second]
        path.write_text(json.dumps(record))
        with self.assertRaisesRegex(ValueError,'Unmatched forward'):
            snap.inspect(self.root)

    def test_missing_registration(self):
        (self.root/next(iter(snap.REGISTERED))/'registration.json').unlink()
        with self.assertRaisesRegex(ValueError,'Missing forward registration'):
            snap.prepare(self.root,self.dest)

    def test_restore_and_detect_loss(self):
        report = snap.prepare(self.root, self.dest)
        self.assertEqual(snap.verify(self.dest), report)
        self.assertEqual(report['scores'], 1)
        with self.assertRaises(FileExistsError):
            snap.prepare(self.root, self.dest)
        (self.dest / self.options.relative_to(self.root)).unlink()
        with self.assertRaisesRegex(ValueError, 'manifest'):
            snap.verify(self.dest)

    def test_reject_wrong_forecast(self):
        data = dict(forecast='different')
        self.options.write_text(json.dumps(dict(data=data,sha=snap.digest(data))))
        with self.assertRaisesRegex(ValueError, 'Unmatched option'):
            snap.prepare(self.root, self.dest)

    def test_reject_orphan_call(self):
        db = sqlite3.connect(self.root / snap.NEWS)
        db.executescript("UPDATE stories SET version='2';")
        db.close()
        with self.assertRaisesRegex(ValueError, 'story version'):
            snap.prepare(self.root, self.dest)

    def test_inventory_linkage(self):
        day = '2026-12-04'
        data = dict(observed='2026-12-09T15:31:00Z',
                    payload=dict(metadata=dict(time_period=dict(end_date=day))))
        sha = snap.digest(data)
        source = self.root / snap.INVENTORY / (day+'.json')
        source.write_text(json.dumps(dict(data=data,sha=sha)))
        result = dict(call=dict(week=day,archive=sha,group='above'),status='measured')
        def save(path):
            path.write_text(json.dumps(dict(result=result,sha=snap.digest(result))))
        quote = self.root / snap.QUOTES / source.name
        save(quote)
        self.assertEqual(snap.inspect(self.root)['paired_quotes'], 1)
        save(source.with_suffix('.score.json'))
        report = snap.prepare(self.root, self.dest)
        self.assertEqual(report, snap.verify(self.dest))
        self.assertEqual(report['inventory_scores'], 1)
        result['call']['group'] = 'below'
        save(quote)
        with self.assertRaisesRegex(ValueError, 'Unmatched inventory'):
            snap.inspect(self.root)
        source.unlink()
        with self.assertRaisesRegex(ValueError, 'Unmatched inventory'):
            snap.inspect(self.root)

    def test_scoring_files_preserved_and_checked(self):
        for name in ("forecast-outcomes/fxi.json", "late-targets-v1/2026-12-28.call.json",
                     "late-target-sector/2026-12-24.json"):
            path = self.root/"research_runs"/name
            path.parent.mkdir()
            payload = {"test": name}
            path.write_text(json.dumps(dict(payload=payload,sha=snap.digest(payload))))
        manifest = snap.prepare(self.root,self.dest)
        self.assertEqual(manifest, snap.verify(self.dest))
        target = self.dest/path.relative_to(self.root)
        target.write_text(json.dumps(dict(payload={},sha=snap.digest(payload))))
        with self.assertRaisesRegex(ValueError,"Invalid scoring archive"):
            snap.verify(self.dest)
        target.unlink()
        with self.assertRaisesRegex(ValueError,"differs from manifest"):
            snap.verify(self.dest)

    def test_unexpected_score_file_not_exported(self):
        folder = self.root/"research_runs/forecast-outcomes"
        folder.mkdir()
        (folder/"credentials.json").write_text("{}")
        with self.assertRaisesRegex(ValueError,"Unexpected scoring filename"):
            snap.prepare(self.root,self.dest)
        self.assertFalse(self.dest.exists())
