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

    def test_reference_only_uses_measured_pairs(self):
        from analysis.official_sales_prior import summarize
        a = dict(date="a",gap=1,purchases=2,sales=1)
        b = dict(date="b",gap=None,purchases=50,sales=None)
        c = dict(date="c",gap=-2,purchases=-3,sales=-1)
        result = summarize([a,b,c])
        self.assertEqual(result["paired"],2)
        self.assertEqual(result["wins"],1)
        self.assertEqual(result["purchase_pp"],-.5)
        self.assertEqual(result["mean_pp"],-.5)
        self.assertIsNone(summarize([b])["mean_pp"])
        with self.assertRaises(ValueError):
            summarize([a,a])

    def test_dashboard_never_fetches(self):
        from analysis import official_sales_pair as pair
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from datetime import timedelta
        with TemporaryDirectory() as tmp, patch.object(pair,"plan",return_value={"baskets":{}}), patch.object(pair,"clients") as broker:
            root = Path(tmp)
            path = root/pair.sales.ROOT/"paired.json"
            with patch.object(pair,"utc_now",return_value=pair.ENTRY-timedelta(minutes=2)):
                with self.assertRaises(FileNotFoundError):
                    pair.check(root,write=False)
            self.assertFalse(path.exists())
            pair.publish(path,dict(call={"baskets":{}},registered=(pair.ENTRY-timedelta(minutes=1)).isoformat()))
            with patch.object(pair,"utc_now",return_value=pair.DUE):
                self.assertEqual(pair.check(root,write=False)["status"],"awaiting quotes")
            broker.assert_not_called()
