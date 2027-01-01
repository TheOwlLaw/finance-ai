from unittest import TestCase
from unittest.mock import patch

from analysis.praise_delay import entry
from finance_ai.executive_praise import praise, review, parse_timestamp
from finance_ai.official_statements import classify


class PraiseTests(TestCase):
    title = "Trump Praises NVIDIA CEO Jensen Huang, Says Chips Could Improve (NVDA) - News"

    def test_separate_review(self):
        self.assertEqual(praise(self.title)["symbol"], "NVDA")
        self.assertIsNone(classify(self.title))
        for change in ("Trump Praises NVIDIA", "Trump Praises NVIDIA CEO, Buys Shares",
                       "Trump Praises NVIDIA CEO, Apple CEO", "Trump Praises NVIDIA CEO?",
                       "Trump Praises NVIDIA CEO, Says Chips Could Improve (AMD)",
                       "Trump Praises NVIDIA CEO Could Resign", "Trump Praises NVIDIA CEO - Correction"):
            self.assertIsNone(praise(change), change)

    def test_delay_and_earliest_entry(self):
        row = dict(published="2026-12-17T12:04:25Z", observed="2026-12-17T16:30:29Z")
        with patch("finance_ai.executive_praise.reports", return_value=[
                row, dict(row, published=None), dict(row, observed="2026-12-16T00:00:00Z")]):
            self.assertEqual(list(review(None)), [dict(row, delay_minutes=266.1)])
        day = dict(date="2026-12-17", open="09:30")
        for key, expected in [("published","14:35:00"), ("observed","16:45:29")]:
            self.assertEqual(entry(day, parse_timestamp(row[key])),
                             parse_timestamp("2026-12-17T"+expected+"Z"))
