from datetime import timedelta
from unittest import TestCase
from analysis.stale_shadow import windows, score
from finance_ai.timeutils import parse_timestamp


class ShadowReplay(TestCase):
    def setUp(self):
        self.start = parse_timestamp('2026-12-24T14:30:20Z')
        self.sessions = {'2026-12-24':dict(date='2026-12-24',open='09:30',close='13:00')}

    def row(self, event, offset):
        a = self.start+timedelta(minutes=offset)
        return event,'AMD','sell',a.isoformat(),(a+timedelta(hours=1)).isoformat(),3600

    def test_market_hours_and_independent_windows(self):
        rows = [self.row(i,m) for i,m in [(1,-1),(2,0),(2,0),(3,1),(4,60),(5,150)]]
        counts, eligible = windows(rows,self.sessions,self.start+timedelta(minutes=135))
        self.assertEqual(dict(counts),dict(outside_session=2,duplicate=1,eligible=1,overlap=1,pending=1))
        _,_,first,last = eligible[0]
        self.assertGreater(first,self.start)
        self.assertLessEqual(last+timedelta(minutes=1),self.start+timedelta(hours=1))

    def test_price_coverage_and_direction(self):
        _, calls = windows([self.row(1,0)],self.sessions,self.start+timedelta(hours=2))
        ticker,side,first,last = calls[0]
        raw = {s:[dict(t=(first+timedelta(minutes=i)).isoformat(),o=100,c=c) for i in range(59)]
               for s,c in [('AMD',102),('SPY',101)]}
        self.assertAlmostEqual(score(ticker,side,first,last,raw)['after_20bp_pp'],-1.2)
        raw['AMD'].pop(5)
        with self.assertRaises(ValueError):
            score(ticker,side,first,last,raw)
