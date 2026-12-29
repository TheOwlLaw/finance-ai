import unittest
from unittest.mock import patch

from analysis.official_sales import match
from analysis.official_sales_pair import groups, score


class SaleTests(unittest.TestCase):
    def test_strict_attribution(self):
        row = "Example (NYSE:ABC) Shares Unloaded by Rep. Jane Doe - MarketBeat"
        self.assertEqual(match(row)["symbol"],"ABC")
        self.assertEqual(match("Rep. Jane Doe Sells Off Shares of Example (NASDAQ:ABC) - MarketBeat")["speaker"],"Rep. Jane Doe")
        for text in ["Example?", "Example Options", "Example (NYSE:XYZ)", "Rumor", "Spouse"]:
            self.assertIsNone(match(row.replace("Example",text)))
        self.assertIsNone(match(row.replace("ABC","SPY")))
        self.assertIsNone(match(row.replace("Rep.","CEO")))

    def test_exclude_conflicts(self):
        self.assertEqual(groups({"X","Y"},{"Y","Z"}),dict(purchases=["X"],sales=["Z"],excluded=["Y"]))

    @patch("analysis.official_sales_pair.replay")
    def test_compare_only_valid_pairs(self, replay):
        for n,expected in ((0,None),(1,3)):
            replay.side_effect = [dict(entered=1,gap_pp=2),dict(entered=n,gap_pp=-1)]
            self.assertEqual(score(groups({"X"},{"Y"}),{})["purchase_minus_sale_pp"],expected)
