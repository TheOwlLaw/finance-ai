from unittest import TestCase

from analysis.holding_size import classify, summarize


class HoldingSizeTests(TestCase):
    row = dict(TRANS_CODE="P", DIRECT_INDIRECT_OWNERSHIP="D",
               TRANS_ACQUIRED_DISP_CD="A", SHRS_OWND_FOLWNG_TRANS_FN="",
               SHRS_OWND_FOLWNG_TRANS="125", TRANS_SHARES="25")

    def test_denominator_is_prior_balance(self):
        self.assertEqual(classify([self.row]), "large")
        for ending, label in [("126", "small"), ("25", "new"), ("24", "unknown"),
                              ("", "unknown"), ("NaN", "unknown")]:
            self.assertEqual(classify([dict(self.row, SHRS_OWND_FOLWNG_TRANS=ending)]), label)

    def test_ambiguity(self):
        self.assertEqual(classify([self.row, self.row]), "unknown")
        for change in [dict(SHRS_OWND_FOLWNG_TRANS_FN="F1"),
                       dict(DIRECT_INDIRECT_OWNERSHIP="I"), dict(TRANS_CODE="S")]:
            self.assertEqual(classify([{**self.row, **change}]), "unknown")

    def test_issuer_weight_and_missing_prices(self):
        rows = [dict(issuer_cik=k, excess_return=v, benchmark_return=.04)
                for k, v in [(1, .12), (1, .12), (2, -.06), (3, None)]]
        self.assertEqual(summarize(rows), (3, 4, 6, 12, 3, -21.5))
