from datetime import timedelta
from unittest import TestCase
from analysis.disclosed_entry import review, study


class EntryReviewTests(TestCase):
    def setUp(self):
        self.time = study.ENTRY - timedelta(seconds=1)
        self.received = self.time - timedelta(hours=1)
        quote = {"bp":100, "ap":100.01, "bs":10, "as":10, "t":self.time.isoformat()}
        self.raw = dict(SPY=quote, BMY=quote, CMS=dict(quote, ap=101))

    def test_opening_checks_and_revisions(self):
        later = dict(self.raw, BMY=dict(self.raw["BMY"], ap=100.02))
        rows = {r["Ticker"]: r for r in review(self.raw, self.received, later)}
        self.assertEqual(rows["BMY"]["Check"], "pass")
        self.assertTrue(rows["BMY"]["Changed at replay"])
        self.assertFalse(rows["SPY"]["Changed at replay"])
        self.assertEqual(rows["CMS"]["Check"], "spread")
        self.assertEqual(rows["KEY"]["Check"], "unavailable")

    def test_receipt_must_precede_quote(self):
        with self.assertRaises(ValueError):
            review(self.raw, self.time)

    def test_missing_benchmark(self):
        del self.raw["SPY"]
        self.assertTrue(all(r["Check"] == "benchmark" for r in review(self.raw, self.received)))
