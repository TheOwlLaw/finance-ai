from unittest import TestCase
from finance_ai.headline_close import evaluate


class ClosingTests(TestCase):
    def test_failed_entry_blocks_close(self):
        for key in ('Entry','Recheck'):
            status, gap = evaluate(dict(failures={key:'spread'}),'V',{})
            self.assertIn('Entry rejected',status)
            self.assertIsNone(gap)

    def test_new_exit_independent_of_morning(self):
        check = dict(failures={'Exit':'missing'},
                     points={'Recheck':{'V':dict(ask=100),'SPY':dict(ask=200)}})
        status, gap = evaluate(check,'V',dict(quotes={'V':dict(bid=103),'SPY':dict(bid=202)}))
        self.assertEqual(status,'Passed')
        self.assertAlmostEqual(gap,2)
        self.assertIsNone(evaluate(check,'V',dict(failure='stale'))[1])
