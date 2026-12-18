from unittest import TestCase
from finance_ai.first_hour import compare, parse_timestamp, timedelta


class FirstHourTests(TestCase):
    def setUp(self):
        self.opening = parse_timestamp('2026-12-17T09:30:00-05:00')
        self.raw = {s:[dict(t=(self.opening+timedelta(minutes=m)).isoformat(), o=p)
                       for m,p in zip((0,5,60),prices)]
                    for s,prices in [('DBC',(100,101,101)),('SPY',(100,100,100))]}

    def test_delay_and_cost(self):
        result = compare(self.raw, self.opening, 10)
        self.assertAlmostEqual(result[0]['spy_minus_dbc_pp'], -.999/1.001)
        self.assertAlmostEqual(result[5]['spy_minus_dbc_pp'], 0)
        self.assertLess(result[5]['net_pct']['SPY'], 0)

    def test_no_stale_fill(self):
        self.raw['DBC'].pop()
        with self.assertRaises(ValueError):
            compare(self.raw, self.opening, 10)

    def test_duplicate(self):
        self.raw['DBC'].append(self.raw['DBC'][0])
        with self.assertRaises(ValueError):
            compare(self.raw, self.opening, 10)
