import json
import unittest
from finance_ai.event_gates import summarize


def record(score, title='', reasons=()):
    return dict(title=title,summary='',category='test',label='NO_ACTION',
                score=score,confidence=0,gate_reasons_json=json.dumps(reasons),
                published_at='2026-12-18T14:00:00Z',provider_time=None,
                retrieved_at='2026-12-18T15:00:00Z')


class TestEventGates(unittest.TestCase):
    def test_boundaries(self):
        for title, score in [('',96),('Emergency',76)]:
            rows = [record(score,title),record(score-.01,title)]
            result = summarize(rows,['test'],.65)
            self.assertEqual(result['counts']['potential_confidence'],1)
            self.assertEqual(result['counts']['eligible_score'],0)
            self.assertEqual(summarize(rows,[],.65)['counts']['category'],0)

    def test_delayed_and_multiple_symbols(self):
        row = record(80,reasons=['event is stale (3600s old)','A lacks a valid liquidity snapshot',
                                 'B lacks a valid liquidity snapshot'])
        result = summarize([row],['test'],.65)
        self.assertEqual(result['counts']['potential_confidence'],0)
        self.assertEqual(result['no_delay_estimate'],1)
        self.assertEqual(result['original_flags_when_restored'],dict(stale=1,quotes=1))
        self.assertEqual(result['blockers'],{})
