from unittest import TestCase
from finance_ai.form4_times import summarize


class TimingTests(TestCase):
    def test_failures_keep_full_denominator(self):
        quote = dict(bid=100,ask=100.01,time='2026-12-17T14:34:59Z')
        rows = [dict(SPY=quote,A=a) for a in (
            quote, dict(error='missing'), dict(quote,ask=101),
            dict(quote,time='2026-12-17T14:34:52Z'))]
        result = summarize(rows,['A'])
        self.assertEqual(result,dict(passes=1, missing=1, wide=1, skew=1,
                                     median_bp=1,by_symbol={'A':1}))

    def test_no_usable_quotes(self):
        q = dict(bid=100,ask=100.01,time='2026-12-17T14:34:59Z')
        result = summarize([dict(SPY=q,A=dict(error='missing'))],['A'])
        self.assertIsNone(result['median_bp'])
        with self.assertRaises(ValueError):
            summarize([dict(SPY=dict(error='missing'),A=q)],['A'])
