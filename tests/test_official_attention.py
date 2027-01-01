from unittest import TestCase
from finance_ai.official_attention import eligibility, measure, START, timedelta


class AttentionTests(TestCase):
    def test_attribution_before_single_issuer_signal(self):
        row = dict(published='Thu, 17 Dec 2026 18:00:00 GMT',
                   observed=START.isoformat(), mentions=['Nvidia'])
        for headline in ('Trump Media stock trades after Nvidia news',
                         'Trump Jr. discusses Nvidia stock trades',
                         'Trump Put protects Nvidia as stock trades higher',
                         'Trump comments as Nvidia stock trades at $100',
                         'Trump comments as Nvidia stock trades below book value'):
            self.assertEqual(eligibility(dict(row, title=headline), START), 'Ambiguous attribution')
        title = 'Trump discloses Nvidia stock trades at White House - Trump Media'
        self.assertEqual(eligibility(dict(row, title=title), START), 'Eligible')

    def test_freshness(self):
        row = dict(published='Thu, 17 Dec 2026 18:00:00 GMT',
                   observed=START.isoformat(),mentions=['Nvidia'])
        self.assertEqual(eligibility(row,START),'Eligible')
        self.assertEqual(eligibility(row,START+timedelta(hours=7)),'Expired')
        self.assertEqual(eligibility(dict(row,mentions=['Nvidia','Apple']),START),'Ambiguous or unsupported')
        self.assertEqual(eligibility(dict(row,published='Thu, 17 Dec 2026 10:00:00 GMT'),START),'Late arrival')
        self.assertEqual(eligibility(dict(row,published='Thu, 17 Dec 2026 17:59:59 GMT'),START),'Before study')

    def test_negative_gap_is_large(self):
        days = list(range(21))
        prices = {s:{d:dict(o=100,c=101) for d in days} for s in ('SPY','NVDA')}
        prices['NVDA'][20]['c'] = 97
        score = measure(days,prices,'NVDA')
        self.assertTrue(score['above'])
        self.assertAlmostEqual(score['absolute_pp'],4)
        self.assertEqual(score['median_pp'],0)
        with self.assertRaises(ValueError):
            measure(days[:-1],prices,'NVDA')
