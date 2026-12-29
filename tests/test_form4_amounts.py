from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
from analysis.form4_amounts import compare,amounts,contrast


class AmountTests(TestCase):
    def test_missing_price_does_not_reassign_groups(self):
        row = compare(dict(A=1,B=2,C=3,D=4),dict(A=None,B=2,C=3,D=1))
        self.assertEqual((row["high"],row["low"]),(2,2))
        self.assertEqual((row["wins"],row["losses"],row["missing"]),(1,2,3))

    def test_excludes_median_and_ties(self):
        row = compare(dict(A=1,B=2,C=2,D=3),dict(A=1,B=2,C=4,D=1))
        self.assertEqual(row["high"],row["low"])
        self.assertEqual(row["wins"]+row["losses"],4)

    def test_filing_must_be_known_by_screen(self):
        key = "000000012326000001"
        t = "2026-12-18T12:00Z"
        snapshot = dict(picks={"ABC":{key:t}},checked=t)
        item = dict(url="https://www.sec.gov/Archives/edgar/data/1/000000012326000001/0000000123-26-000001-index.htm",
                    result=dict(symbol="ABC"),published=t,checked=t)
        with patch("analysis.form4_amounts.load",return_value=item),patch("analysis.form4_amounts.screen",return_value=25):
            self.assertEqual(amounts(Path("."),snapshot,["ABC"]),{"ABC":(25,25)})
            snapshot["checked"]="2026-12-18T11:59Z"
            with self.assertRaises(ValueError):
                amounts(Path("."),snapshot,["ABC"])

    def test_prior_trend_can_reverse_spread(self):
        row = contrast(dict(A=1,B=2,C=3),dict(A=dict(gap=1,change=2),
                       B=dict(gap=None,change=None),C=dict(gap=3,change=1)))
        self.assertEqual((row["spread"],row["adjusted"]),(2,-1))
        self.assertEqual((row["min_margin"],row["max_margin"]),(-1,3))

    def test_no_spread_if_one_group_missing(self):
        row = contrast(dict(A=1,B=2),dict(A=dict(gap=None,change=None),B=dict(gap=2,change=1)))
        self.assertIsNone(row["spread"])
        self.assertIsNone(row["adjusted"])
