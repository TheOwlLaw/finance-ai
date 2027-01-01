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

    def test_product_and_public_buyers(self):
        for title in ("Trump bought Intel chips", "Trump bought Apple phones",
                      "Trump buys Oracle shares for the government", "Trump bought Microsoft stock options",
                      "Trump bought shares in Tesla on behalf of Treasury"):
            self.assertIsNone(classify(title))
        self.assertEqual(classify("Trump bought Intel shares")["mentions"], ["Intel"])

    def test_ceiling_only_review(self):
        from finance_ai.purchase_context import untickered
        from finance_ai.official_statements import purchase
        title = "Sen. Jane Doe Buys Example Company Stock, Buying Up To $15,000"
        self.assertEqual(untickered(title+" - Outlet"), dict(speaker="Sen. Jane Doe",
                         company="Example Company",ceiling=15000))
        self.assertIsNone(purchase(title))
        for text in (title+" Of ABC",title+"?",title.replace("15,000","15,00"),
                     title.replace("Company","Government"), title+" - $ABC"):
            self.assertIsNone(untickered(text))
