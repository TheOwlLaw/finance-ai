from unittest import TestCase
from finance_ai.official_statements import purchase, suffix_purchase
from finance_ai.official_suffix_timing import times


class SupplementalTests(TestCase):
    def test_suffix_only(self):
        title='Rep. Jane Smith, Jr. Purchases Shares of Example (NASDAQ:ABC)'
        self.assertIsNone(purchase(title))
        self.assertEqual(suffix_purchase(title)['symbol'],'ABC')
        self.assertEqual(suffix_purchase('Example (NYSE:EX) Stock Purchase Revealed by Sen. John Smith, III - News')['speaker'],'Sen. John Smith, III')
        for bad in [title.replace(', Jr.',''), title.replace('ABC','SPY'),title+' (NYSE:Z)',
                    title.replace('Purchases','Denies Buying'),title.replace('ABC','abc')]:
            self.assertIsNone(suffix_purchase(bad))

    def test_receipt_time(self):
        day=dict(date='2026-12-17',open='09:30',close='16:00')
        row=dict(published='2026-12-17T07:12:24Z',observed='2026-12-17T16:38:14Z')
        self.assertEqual(times(row,day)[1].minute,39)
        self.assertIsNone(times(dict(row,observed='2026-12-17T20:55:00Z'),day))
