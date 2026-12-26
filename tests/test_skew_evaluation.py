import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from finance_ai.skew_evaluation import paired, summarize
from finance_ai.strategy_experiment import digest


class SkewEvaluationTests(TestCase):
    def test_overlap_pending_and_ties(self):
        rows = [dict(first=i,last=i+20,net=v,skew=1,realized=i)
                for i,v in [(1,.01),(21,-.02),(22,-.01),(43,None),(65,.02)]]
        report = summarize(rows[::-1])
        sample = report['nonoverlapping']
        self.assertEqual((sample['count'],sample['skew_auc'],sample['realized_auc']),(2,.5,1.))
        self.assertEqual(report['all_mature']['count'],4)
        self.assertTrue(report['reserved'])
        self.assertEqual(report['status'],'insufficient_evidence')

    def test_requires_baseline_improvement_and_both_classes(self):
        rows = [dict(first=f'{i:03}',last=f'{i:03}',net=(-1)**i,skew=i%2,realized=0) for i in range(20)]
        self.assertEqual(summarize(rows)['status'],'descriptive_pass')
        self.assertEqual(summarize([dict(r,realized=r['skew']) for r in rows])['status'],'rejected')
        self.assertIsNone(summarize([dict(r,net=0) for r in rows])['nonoverlapping']['skew_auc'])

    def test_refuses_late_snapshot_and_wrong_outcome(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/'2026-12-15.json'
            options = Path(folder)/'options.json'
            p = dict(observed='2026-12-16T01:00:00Z',next_open='2026-12-16T14:30:00Z',
                     result=dict(day=path.stem,stats=dict(SPY=dict(annual_vol=.2))))
            path.write_text(json.dumps(dict(payload=p,sha=digest(p))))
            def save(stamp):
                data = dict(forecast=digest(p),feed='indicative',observed=stamp,
                            results=dict(SPY=dict(status='measured',skew_points=3)))
                options.write_text(json.dumps(dict(data=data,sha=digest(data))))
            save(p['next_open'])
            with self.assertRaises(ValueError):
                paired(path,options)
            save(p['observed'])
            self.assertIsNone(paired(path,options)['net'])
            path.with_suffix('.score.json').write_text(json.dumps(dict(sha='wrong',result={})))
            with self.assertRaises(ValueError):
                paired(path,options)
            record = dict(sha=digest(p), checked='2027-01-15T22:00:00Z',
                          result=dict(status='measured',first='2026-12-16',last='2027-01-15',
                                      returns=dict(benchmark=-.023)))
            path.with_suffix('.score.json').write_text(json.dumps(record))
            self.assertEqual(paired(path,options)['net'], -.023)
