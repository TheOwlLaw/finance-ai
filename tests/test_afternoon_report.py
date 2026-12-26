from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from finance_ai.afternoon_breadth import SECTORS, predict, store
from finance_ai.afternoon_report import describe, scorecard, at, FUNDS, ROOT, LIMITS, digest


class ReportTests(TestCase):
    def setUp(self):
        day = self.day = '2026-12-17'
        prices = dict.fromkeys(SECTORS+['SPY'],100)
        self.call = dict(day=day,first=prices,last=prices,observed=at(day,'12:20').isoformat(),
                         rule=[SECTORS,6,'13:00','15:50',LIMITS],prediction=predict(prices,prices))
        first = {s:dict(time=at(day,'12:59:59').isoformat(),bid=100,ask=100) for s in FUNDS}
        last = {s:dict(time=at(day,'15:49:59').isoformat(),bid=p,ask=p)
                for s,p in zip(FUNDS,[100,99,101])}
        returns = {s:last[s]['bid']/100-1 for s in FUNDS}
        self.result = dict(first=first,last=last,registration=digest(self.call),status='measured',
                           returns=returns,gap=returns['QQQ'])
        self.now = at(day,'16:06')

    def test_archive_and_controls(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/ROOT).mkdir(parents=True)
            path = root/ROOT/(self.day+'.json')
            store(path,self.call)
            rows,stats = scorecard(root,self.now)
            self.assertEqual(rows[0]['Status'],'Awaiting collector')
            self.assertEqual(stats,[])
            store(path.with_suffix('.score.json'),self.result)
            rows,stats = scorecard(root,self.now)
            self.assertAlmostEqual(rows[0]['Model'],1)
            self.assertEqual([r['Wins'] for r in stats],[1,1,0])
            self.assertEqual(stats[-1]['Ties'],1)

    def test_gate(self):
        with self.assertRaises(ValueError):
            describe(self.day,self.call,self.result,at(self.day,'16:05'))
        with self.assertRaises(ValueError):
            describe(self.day,self.call,dict(self.result,gap=1),self.now)
        self.result['last']['SPY']['time'] = at(self.day,'15:48').isoformat()
        with self.assertRaises(ValueError):
            describe(self.day,self.call,self.result,self.now)

    def test_unavailable(self):
        result = dict(registration=digest(self.call),status='unavailable',reason='spread')
        self.assertNotIn('Model',describe(self.day,self.call,result,self.now))
