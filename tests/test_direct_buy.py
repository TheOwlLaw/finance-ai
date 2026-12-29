from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from analysis import direct_buy as buy, endorsement_quotes as eq


class DirectTests(TestCase):
    def test_direct(self):
        for text in ("Trump recommends buying Intel stock",
                     "President Donald Trump says investors should buy shares of Intel - News",
                     "Sen. Jane Smith tells investors to buy shares in Intel."):
            self.assertEqual(buy.classify(text)["symbol"],"INTC")

    def test_rejections(self):
        good = "Trump recommends buying Intel shares"
        for text in (good+" - Denied",good+" - Fact Check",good+" after selling Apple stock",
                     "Trump backs Intel stock", "Analyst says "+good,good+"?",good+" - Rumors"):
            self.assertIsNone(buy.classify(text))
        for url in ("https://user@example.org","https://bad:port","http://news.org"):
            self.assertIsNone(buy.attributed(good,url))

    def test_registration_is_separate_and_forward_only(self):
        with TemporaryDirectory() as tmp, patch.object(eq,"utc_now",return_value=buy.START):
            root = eq.Path(tmp)
            title = "Trump recommends buying Intel shares"
            row = dict(**buy.classify(title),headline=title,observed=buy.START.isoformat(),
                       published="2026-12-29T10:39:59Z",url="https://example.org")
            with patch.object(eq,"reports",return_value=[row]):
                self.assertFalse(eq.report(root,None,True,direct=True)["rows"])
                row["published"] = row["observed"]
                self.assertEqual(eq.report(root,None,True,direct=True)["rows"][0]["Stock"],"INTC")
                self.assertFalse(eq.report(root,None,True)["rows"])
                self.assertFalse((root/eq.BASE).exists())
