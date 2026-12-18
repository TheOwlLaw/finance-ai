from unittest import TestCase
from finance_ai.dollar_relative import state, compare, analogues


class RelativeTests(TestCase):
    def test_signal_uses_prior_21_sessions_only(self):
        days = list(range(23))
        bars = {s:{i:dict(c=100) for i in days} for s in ('DBC','SPY')}
        bars['DBC'][21]['c'] = 98
        bars['SPY'][21]['c'] = 95
        bars['SPY'][22]['c'] = 200
        self.assertEqual(state(days,bars,21,'DBC'),(False,False,False))
        with self.assertRaises(ValueError):
            state(days,bars,20,'DBC')

    def test_signed_difference_and_controls(self):
        base = dict(pick='DBC',entry='2022-01-01',phase=0)
        rows = [dict(base,rising=True,state=(False,False,False),gap_pp=5),
                dict(base,rising=False,state=(False,False,True),gap_pp=3),
                dict(base,rising=True,state=(True,True,True),gap_pp=20)]
        result = compare(rows)
        self.assertEqual(result['disagreements'],[dict(phase=0,n=2,mean_pp=1)])
        self.assertEqual(result['controls'][0]['informative'],0)

    def test_spacing_and_matching(self):
        current = dict(pick='DBC',rising=True,state=(False,False,False))
        rows = [dict(current,index=i) for i in [1,21,22,43]]
        rows[-1]['rising'] = False
        self.assertEqual([r['index'] for r in analogues(rows,current)],[1,22])
