from unittest import TestCase
from unittest.mock import Mock
from finance_ai.afternoon_history import measure, summarize
from finance_ai.afternoon_timing import timing, rotations


class HistoryTests(TestCase):
    def test_timing_against_fixed_counts(self):
        rows = [dict(status='measured',target=s,returns=dict(QQQ=v,RSP=0,SPY=0))
                for s,v in [('QQQ',.01),('RSP',-.01),('RSP',0)]]
        rows.append(dict(status='unavailable'))
        self.assertEqual(timing(rows),dict(qqq=1,rsp=2,assignments=3,as_good=1,timing_bps=33.333))
        self.assertEqual(summarize(rows)['QQQ'],dict(wins=1,ties=2,losses=0,mean_bps=33.333))

    def test_rotation_keeps_allocations_and_counts_ties(self):
        rows = [dict(status='measured', target=s, returns=dict(QQQ=v,RSP=0))
                for s,v in [('QQQ',.01),('RSP',-.01)]] * 12
        self.assertEqual(rotations(rows), dict(sessions=24, qqq=12, mean_bps=50,
                         timing_bps=50, as_good=12, stressed_bps=48))
        self.assertIsNone(rotations([dict(status='unavailable')]))

    def test_ties(self):
        rows = [dict(status='measured',target=s,returns=dict(QQQ=.01,RSP=0,SPY=0))
                for s in ['QQQ','RSP']]
        self.assertEqual(timing(rows)['as_good'],2)
        self.assertEqual(timing(rows)['timing_bps'],0)
        self.assertIsNone(timing([]))

    def test_no_forward_overlap(self):
        market = Mock(feed='sip')
        with self.assertRaises(ValueError):
            measure('2026-12-17',market)
        market.adjusted_minutes_batch.assert_not_called()
