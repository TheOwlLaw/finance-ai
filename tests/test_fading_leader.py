from unittest import TestCase
from unittest.mock import patch

from finance_ai.fading_leader import cohorts, evaluate, read


class FadingTests(TestCase):
    def test_requires_two_declines(self):
        r = dict(recent=-.1,month=0)
        context = dict(original='DBC',rows=dict(DBC=r),positive=2)
        self.assertEqual(cohorts(context),[])
        r['month'] = -.01
        self.assertEqual(cohorts(context),['fading','dbc_fading'])
        context['positive'] = 1
        self.assertEqual(len(cohorts(context)),4)
        context['original'] = None
        self.assertFalse(cohorts(context))

    def test_nonoverlap_and_incomplete_tail(self):
        days = list(range(169))
        bars = {s:{d:dict(o=100,c=100) for d in days} for s in ('DBC','SPY')}
        bars['DBC'][127]['o'] = 50
        bars['DBC'][147]['c'] = 60
        plan = read('config/fading_leader_v1.json')
        context = dict(original='DBC',positive=1,rows=dict(DBC=dict(recent=-.1,month=-.01)))
        with patch('finance_ai.fading_leader.explain',return_value=context):
            report = evaluate(days,bars,plan,dict(symbols=list(bars)))
        group = report['groups']['dbc_sole_positive_fading']
        self.assertEqual((group['days'],group['mature_days'],group['windows']),(43,22,2))
        self.assertEqual([r['day'] for r in group['rows']],[126,147])
        self.assertAlmostEqual(group['rows'][0]['leader'],1.2*.999/1.001-1)
        self.assertEqual(group['status'],'inconclusive')
