from unittest import TestCase
from finance_ai.form4_screen import eligible, assess, parse_timestamp


class ScreenTests(TestCase):
    def test_screening_time_and_duplicates(self):
        calendar = [dict(date='2026-12-'+d,open='09:30') for d in ('17','18')]
        now = parse_timestamp('2026-12-18T14:14:59Z')
        row = {'Symbol':'ABC','Published UTC':'2026-12-17T14:15:00Z',
               'Screened UTC':'2026-12-18T14:14:59Z',
               'SEC':'https://www.sec.gov/Archives/edgar/data/1/000000012326000001/0000000123-26-000001-index.htm'}
        self.assertEqual(len(eligible([row,row],calendar,now,{'ABC':{1}})['ABC']),1)
        self.assertFalse(eligible([row],calendar,now,{'ABC':{1,2}}))
        row['Screened UTC']='2026-12-18T14:15:00Z'
        self.assertFalse(eligible([row],calendar,parse_timestamp(row['Screened UTC']),{'ABC':{1}}))

    def test_three_pairs_and_fractional(self):
        asset = dict(symbol='ABC',tradable=True,fractionable=True)
        q = dict(time='2026-12-17T14:34:59Z',bid=100,ask=100.01)
        valid = dict(SPY=q,ABC=q)
        invalid = dict(SPY=q,ABC=dict(error='missing'))
        days = {i:dict(Entry=valid,Exit=valid if i<3 else invalid) for i in range(5)}
        self.assertEqual(assess('ABC',asset,days)['Result'],'Review')
        self.assertNotEqual(assess('ABC',dict(asset,fractionable=False),days)['Result'],'Review')
        days[2]['Entry'] = invalid
        self.assertEqual(assess('ABC',asset,days)['Passes'],2)
        self.assertNotEqual(assess('ABC',asset,days)['Result'],'Review')
        del days[4]
        with self.assertRaises(ValueError):
            assess('ABC',asset,days)
