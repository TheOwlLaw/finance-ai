from unittest import TestCase
from finance_ai.frvo_quotes import coverage, gap


class QuoteTests(TestCase):
    def test_both_times_required(self):
        stock = ['spread']*6 + ['ok']
        legs = {'FRVO':dict(status=stock), 'SPY':dict(status=['ok']*7)}
        self.assertEqual(coverage(legs)['paired'],1)
        self.assertEqual(coverage(legs)['after_five'],0)
        stock[1] = 'ok'
        self.assertEqual(coverage(legs)['after_five'],1)
        stock.pop()
        with self.assertRaises(ValueError):
            coverage(legs)

    def test_rejected_boundary_cannot_score(self):
        entry = dict(FRVO=dict(ask=100),SPY=dict(ask=200))
        end = dict(FRVO=dict(bid=102),SPY=dict(bid=202))
        self.assertIsNone(gap(None,end))
        self.assertIsNone(gap(entry,None))
        self.assertAlmostEqual(gap(entry,end),1)
