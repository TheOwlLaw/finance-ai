from unittest import TestCase
from finance_ai.form4_followup import group, paired


class LaterScreenTests(TestCase):
    def test_cutoff_and_issuer(self):
        row = {'Symbol':'ABC','Screened UTC':'2026-12-17T22:30:00Z',
               'SEC':'https://www.sec.gov/Archives/edgar/data/1/000000012326000001/0000000123-26-000001-index.htm'}
        old = {**row,'Screened UTC':'2026-12-17T22:20:00Z'}
        self.assertEqual(group([old],{}),{})
        self.assertEqual(group([row,row],{'ABC':{1}}),{'ABC':['000000012326000001']})
        with self.assertRaises(ValueError):
            group([row],{'ABC':{2}})

    def test_both_boundaries_same_day(self):
        q = dict(time='2026-12-17T14:34:59Z',ask=100.01,bid=100)
        good = dict(ABC=q,SPY=q)
        wide = dict(ABC=q,SPY=dict(q,ask=101))
        missing = dict(ABC=dict(error='missing'),SPY=q)
        days = {'a':dict(Entry=good,Exit=wide),'b':dict(Entry=missing,Exit=good)}
        self.assertEqual(paired(days,'ABC'),0)
        days['c'] = dict(Entry=good,Exit=good)
        self.assertEqual(paired(days,'ABC'),1)
