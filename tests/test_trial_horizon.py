from unittest import TestCase
from analysis.trial_horizon import summarize


class HorizonTests(TestCase):
    def test_offset_range_keeps_partial_final_group(self):
        row = summarize([1,-1,0,-1,2],2)
        self.assertEqual((row["win_rate"],row["low"],row["high"]),(40,0,66.7))
        self.assertEqual(row["median_pp"],0)

    def test_requires_all_offsets(self):
        with self.assertRaises(ValueError):
            summarize([1,2],3)
