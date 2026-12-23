import json
from unittest import TestCase

from analysis.target_delay import replay, summarize


class DelayTests(TestCase):
    def setUp(self):
        self.day = dict(date='2026-12-21', open='09:30', close='16:00')
        bars = {s: dict(o=100, c=100) for s in ['AMD','SPY']}
        self.daily = {s: [dict(t='2026-12-21T05:00:00Z', **b)] for s,b in bars.items()}
        self.minutes = {s: [dict(t=f'2026-12-21T14:{m}:00Z', o=100) for m in range(35,45)]
                        for s in bars}
        self.row = dict(symbol='AMD',session=self.day['date'],closing='2026-12-21T21:00:00Z',
                        recorded='2026-12-21T14:15:00Z',evidence=json.dumps(dict(bars=bars)),
                        excess=.999/1.001-1)

    def check_replay(self):
        return replay([self.row],self.day,self.minutes,self.daily)

    def test_synchronized_entry_and_cost(self):
        self.minutes['SPY'][0]['o'] = 125
        result = self.check_replay()
        self.assertAlmostEqual(result['window_pp'][0],20+100*self.row['excess'])
        self.assertAlmostEqual(result['window_pp'][-1],100*self.row['excess'])
        summary = summarize([result])
        self.assertAlmostEqual(summary['average_pp'],2+100*self.row['excess'])
        self.assertEqual(summary['days'],1)

    def test_reject_bad_inputs(self):
        for key, value in [('recorded','2026-12-21T14:15:01Z'),('excess',.5)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                replay([dict(self.row, **{key:value})],self.day,self.minutes,self.daily)
        self.daily['AMD'][0]['c'] = 101
        with self.assertRaises(ValueError):
            self.check_replay()
        self.daily['AMD'][0]['c'] = 100
        self.minutes['SPY'].pop(3)
        with self.assertRaises(ValueError):
            self.check_replay()

    def test_no_minute_selection_across_sessions(self):
        days = [dict(opening_pp=0,window_pp=[1,-2]*5),dict(opening_pp=0,window_pp=[-2,1]*5)]
        self.assertEqual(summarize(days)['worst_fixed_minute_pp'],-.5)
