from unittest import TestCase
from finance_ai.purchase_context import classify, DB
from finance_ai.official_watch import DB as primary


class SupplementalReviewTests(TestCase):
    def test_punctuation_and_isolation(self):
        self.assertNotEqual(DB, primary)
        for mark in ("'", "\u2019"):
            self.assertEqual(classify(f"Trump{mark}s Nvidia stock purchases reported - Apple")["mentions"], ["Nvidia"])
        self.assertEqual(classify("Donald Trump bought stock in Home Depot")["mentions"], ["Home Depot"])

    def test_no_inferred_control(self):
        for title in ("Trump's nominee bought Oracle", "Trump bought Intel?",
                      "Trump's ban on Nvidia stock purchases", "Trump bought Applewood"):
            self.assertIsNone(classify(title))
