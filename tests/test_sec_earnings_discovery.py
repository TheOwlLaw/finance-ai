import unittest
from analysis.sec_earnings_discovery import candidates


class EarningsDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.rows=[("8-K - Example (0000000001) (Filer)", "AccNo: 0000000001-26-000001 <br>Item 2.02: Results")]
        self.directory={"0":dict(cik_str=1,ticker="ABC")}

    def test_new_and_already_seen(self):
        self.assertEqual(candidates(self.rows*2,self.directory,set()),[dict(cik="0000000001",symbol="ABC")])
        self.assertFalse(candidates(self.rows,self.directory,{"0000000001"}))
        self.assertFalse(candidates(self.rows,self.directory,set(),{"0000000001-26-000001"}))

    def test_exact_item_and_unique_mapping(self):
        title,summary=self.rows[0]
        self.assertFalse(candidates([(title,summary.replace("2.02","2.01"))],self.directory,set()))
        self.assertFalse(candidates([(title.replace("8-K","8-K/A"),summary)],self.directory,set()))
        self.directory["1"]=dict(cik_str=1,ticker="ABD")
        self.assertFalse(candidates(self.rows,self.directory,set()))
