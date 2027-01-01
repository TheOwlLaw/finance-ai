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

    def test_initial_delay_vs_later_versions(self):
        row = dict(record(80),provider='Example',event_id=1,
                   first_seen='2026-12-18T14:01:00Z')
        later = dict(row,event_id=2,first_seen='2026-12-18T14:45:00Z')
        reverse = dict(row,event_id=3,first_seen='2026-12-18T13:00:00Z')
        current = dict(row,event_id=4,score=98)
        data = summarize([row,later,reverse,current],['test'],.65)
        self.assertEqual([t['event'] for t in data['timing']],[1,2])
        first, second = data['timing']
        self.assertEqual((first['before_minutes'],first['later_minutes']),(1.,59.))
        self.assertTrue(first['meets_at_first'])
        self.assertFalse(second['meets_at_first'])

    def test_source_counts_separate_freshness_from_direction_and_cutoff(self):
        def item(*reasons, **changes):
            return dict(record(90, reasons=reasons), provider="wire", **changes)
        rows = [item("event is stale (3600s old)", "novelty is unsupported"),
                item("publication timestamp is unavailable", published_at=None),
                item("event is not confirmed action"), item("novelty is unsupported"),
                item("A lacks a valid liquidity snapshot"), item("direction remains ambiguous"),
                item(label="LONG_CANDIDATE", confidence=.64),
                item(label="SHORT_CANDIDATE", confidence=.65)]
        stats = summarize(rows, ["test"], .65)["providers"]["wire"]
        self.assertEqual(stats, dict(assessed=8,late=1,missing_time=1,timely=6,
                                     confirmed=5,novel=4,initial_pass=3,directional=2,eligible=1))

    def test_arrival_windows(self):
        from finance_ai.event_gates import arrival_audit
        rows, polls = [], []
        for source, start, end in [("ok","14:00","14:15"),("late","14:10","14:16"),
                                   ("early","13:59","14:01"),("backfill","14:17","14:18")]:
            rows.append(dict(record(80,reasons=["event is stale (3600s old; limit 900s)"]),
                             first_seen="2026-12-18T15:00Z",provider=source,
                             transport="google_news_rss_fallback"))
            polls.append(dict(provider=source,started_at="2026-12-18T"+start+"Z",
                              completed_at="2026-12-18T"+end+"Z"))
        rows.extend([dict(rows[0],first_seen="2026-12-18T14:15Z"),
                     dict(rows[0],first_seen="2026-12-18T13:59Z")])
        data = arrival_audit(rows, ["test"], polls)
        self.assertEqual(data["ok"],dict(late=3,early_receipt=1,prior_poll=1,
                         no_poll=0,before_history=0,unknown=1,rss=3))
        self.assertEqual(data["backfill"]["before_history"],1)
        for key in ("late","early"):
            self.assertEqual(data[key]["no_poll"],1)
