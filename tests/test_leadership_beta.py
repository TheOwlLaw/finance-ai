from unittest import TestCase
from finance_ai.leadership_beta import exposure, omit_year, windows


class BetaTests(TestCase):
    def test_downsize_only_higher_beta(self):
        days = list(range(127))
        def series(scale):
            prices = {0:dict(c=100)}
            for d in days[1:]:
                prices[d] = dict(c=prices[d-1]['c']*(1+scale*(-1)**d*.01))
            return prices
        for scale in (0.,.5,1.,2.):
            r = exposure(days,dict(SPY=series(1),QQQ=series(scale)))
            self.assertAlmostEqual(r['beta'],(1+scale)/2)
            self.assertAlmostEqual(r['beta']*r['invested'],r['benchmark'])
            self.assertEqual(max(r['benchmark'],r['invested']),1.)
        with self.assertRaises(ValueError):
            exposure(days,dict(SPY=series(0),QQQ=series(1)))

    def test_omit_straddling_windows(self):
        rows = [dict(start='2019-12-20',end='2020-03-20'),dict(start='2021-01-01',end='2021-03-31')]
        self.assertEqual(omit_year(rows,'2020'),rows[1:])

    def test_entry_day_cannot_change_weights(self):
        from datetime import date,timedelta
        days = [(date(2017,1,1)+timedelta(days=i)).isoformat() for i in range(-127,63)]
        prices = {s:{d:dict(o=100,c=100+i%2) for i,d in enumerate(days)} for s in ('SPY','QQQ','RSP')}
        first, = windows(days,prices)
        prices['QQQ'][days[127]]['c'] = 120
        prices['QQQ'][days[-1]]['c'] = 110
        second, = windows(days,prices)
        self.assertEqual(first['invested'],second['invested'])
        self.assertGreater(second['matched'],first['matched'])
