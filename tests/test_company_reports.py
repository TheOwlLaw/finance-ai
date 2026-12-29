from unittest import TestCase
from finance_ai.company_reports import company_report, related
from finance_ai.official_statements import purchase


class ReviewTests(TestCase):
    title = "Rep. Jane Doe Buys Example Stock, Buying Up To $15,000 - Benzinga"

    def test_company_only(self):
        self.assertIsNone(purchase(self.title))
        self.assertEqual(company_report(self.title), dict(speaker="Rep. Jane Doe", company="Example", ceiling=15000))
        position = self.title.replace("Buys Example Stock", "Adds To Example Position Again")
        self.assertEqual(company_report(position), company_report(self.title))

    def test_ambiguous(self):
        for name in ("Example and Other", "Example Calls", "Example (NYSE:EX)", "Example?"):
            self.assertIsNone(company_report(self.title.replace("Example", name)))
        self.assertIsNone(company_report(self.title.replace("15,000", "15,00")))
        self.assertIsNone(company_report(self.title.replace(" - ", " Of EX - ")))

    def test_related_is_bounded(self):
        row = dict(company_report(self.title), observed="2026-12-01T12:00:00Z")
        other = dict(speaker=row["speaker"], observed="2026-12-08T12:00:00Z",
                     headline="Example PBC (NASDAQ:EX) Stock Purchase Revealed by Rep. Jane Doe - MarketBeat")
        self.assertEqual(related(row, [other, dict(other, speaker="Rep. Someone Else"),
                                      dict(other, observed="2026-12-08T12:00:01Z"),
                                      dict(other, headline="Other "+other["headline"])]), [other])
