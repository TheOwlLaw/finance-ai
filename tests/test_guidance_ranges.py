import unittest

from finance_ai.filing_exhibits import annual_guidance_ranges


class GuidanceRanges(unittest.TestCase):
    def test_metric_year_units_offsets(self):
        text = ('Earlier results\n\u2022Full-Year 2028 Revenue Guidance(2) Range of $12 to $13 Billion\n'
                'Full Year 2029 Adjusted(1) Diluted EPS Guidance Range of $1.20 to $1.31')
        a, b = annual_guidance_ranges(text)
        self.assertEqual((a['year'], a['unit'], a['midpoint']), (2028, 'billion dollars', '12.5'))
        self.assertEqual((b['year'], b['unit'], b['midpoint']), (2029, 'dollars per share', '1.255'))
        for row in [a,b]:
            self.assertEqual(text[row['start']:row['end']], row['evidence'])

    def test_reject_ambiguous_units_and_context(self):
        base = 'Full-Year 2028 Revenue Guidance Range of $10 to $11'
        for text in [base, base + ' Million withdrawn', 'Prior ' + base + ' Billion',
                     base.replace('Revenue', 'Adjusted Diluted EPS') + ' Million',
                     base.replace('$11', '$9') + ' Billion', base.replace('Range', '\nRange') + ' Million']:
            self.assertEqual(annual_guidance_ranges(text), [])

