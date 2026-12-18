import unittest

from finance_ai.revenue_surprise import extract, select


class RevenueSurpriseTests(unittest.TestCase):
    def setUp(self):
        self.release = (
            'AMD Reports Fourth Quarter and Full Year 2024 Financial Results '
            'Fourth quarter revenue was $9.2 billion Net revenue $ 9,201 $ 8,000 '
            'For the first quarter of 2025, AMD expects revenue to be approximately '
            '$10 billion, plus or minus $300 million.'
        )

    def test_percent_and_absolute(self):
        self.assertEqual(extract('AMD', self.release)[-1], 10300)
        text = ('NVIDIA Announces Financial Results for Fourth Quarter and Fiscal 2024 '
                'Record quarterly revenue of $9.2 billion Revenue $9,201 $8,000 '
                'Outlook for the first quarter of fiscal 2025 is as follows: '
                'Revenue is expected to be $10 billion, plus or minus 2%.')
        self.assertEqual(extract('NVDA', text)[-1], 10200)
        with self.assertRaisesRegex(ValueError, 'disagree'):
            extract('AMD', self.release.replace('9,201', '9,300'))

    def test_exact_ceiling_excluded_and_wrong_target_refused(self):
        def doc(text, date):
            return dict(symbol='AMD', filed_on=date, accession=date, form='8-K', items=['2.02'],
                        exhibits=[dict(content_hash='sample', text_content=text)])

        second = (self.release.replace('Fourth Quarter and Full Year 2024', 'First Quarter 2025')
                  .replace('Fourth quarter', 'First quarter').replace('first quarter', 'second quarter')
                  .replace('9.2', '10.3').replace('9,201', '10,300'))
        docs = [doc(self.release, '2025-01-01'), doc(second, '2025-04-01')]
        self.assertEqual(select(docs, [], {'symbols': ['AMD']})[1], [])
        docs[0] = doc(self.release.replace('first quarter', 'second quarter'), '2025-01-01')
        with self.assertRaisesRegex(ValueError, 'pairing'):
            select(docs, [], {'symbols': ['AMD']})
