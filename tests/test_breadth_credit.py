import unittest
from finance_ai.breadth_credit import episodes, independent_starts


class BreadthCreditTests(unittest.TestCase):
    def test_nonoverlap(self):
        self.assertEqual(independent_starts([126,127,146,147,160,168]), [126,147,168])

    def test_uses_prior_and_current_only_and_excludes_unfinished(self):
        days = list(range(150))
        prices = {s:{d:{'c':100} for d in days} for s in ['S','HYG','LQD']}
        prices['HYG'][126]['c'] = 99
        prices['S'][128]['c'] = 102
        result = episodes(days,prices,['S'])
        self.assertEqual(result['falling'], [126])
        self.assertEqual(result['nondeclining'], [127])
        self.assertEqual(result['all_zero'], [126,127])
        prices['S'][128]['c'] = 100
        self.assertEqual(episodes(days,prices,['S'])['all_zero'],[126,127,128])
