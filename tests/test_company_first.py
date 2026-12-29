from unittest import TestCase
from unittest.mock import patch
from analysis.company_first import match,review,parse_timestamp


class AttributionTests(TestCase):
    def test_explicit_company_first(self):
        for title in ("Nvidia wins backing from Trump - Wire",
                      "NVIDIA (NASDAQ:NVDA) is praised by President Donald Trump",
                      "Nvidia endorsed by Sen. Jane Doe"):
            self.assertEqual(match(title)["symbol"],"NVDA")
        self.assertEqual(match("Apple (AAPL) receives praise from Trump")["symbol"],"AAPL")

    def test_reject_reversal_and_ambiguity(self):
        for title in ("Intel praised by Trump","Amazon backs Trump","Apple CEO endorsed by Trump",
                      "Nvidia backed by Trump?","Nvidia not endorsed by Trump",
                      "Nvidia (AMD) backed by Trump","Nvidia praised by Trump - Satire",
                      "Nvidia backed by Trump and Tesla","Nvidia wins backing from Trump adviser",
                      "Nvidia reportedly backed by Trump","Nvidia stock endorsed by Trump"):
            self.assertIsNone(match(title),title)

    def test_review_requires_known_receipt(self):
        record = dict(symbol="NVDA",speaker="Trump",headline="Nvidia backed by Trump",
                      published="2026-12-29T10:00Z",observed="2026-12-29T11:00Z",url="https://example.org")
        with patch("analysis.company_first.reports",return_value=[record]):
            self.assertFalse(review(None,parse_timestamp("2026-12-29T10:30Z")))
            self.assertEqual(len(review(None,parse_timestamp("2026-12-29T11:30Z"))),1)
