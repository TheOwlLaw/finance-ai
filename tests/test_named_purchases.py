import unittest
from unittest.mock import patch
from analysis import named_purchases as a


class Named(unittest.TestCase):
    title = "Rep. Lucy McBath Adds To Alphabet Position Again, Buying Up To $50,000 - Benzinga"

    def test_proxy(self):
        row = a.parse(self.title)
        self.assertEqual((row["proxy"],row["ceiling"],row["ambiguous"]),("GOOGL",50000,True))

    def test_explicit_purchase(self):
        row = a.parse("Sen. John Boozman Buys CVS Health Stock, Buying Up To $15,000 - Benzinga")
        self.assertEqual(row["proxy"],"CVS")

    def test_exclusions(self):
        for title in [self.title+" update",self.title.replace("Alphabet","Unknown"),
                      self.title.replace("Adds To","Sells"),self.title.replace(" - "," Of GOOG - ")]:
            self.assertIsNone(a.parse(title))

    def test_tamper(self):
        with patch.object(a.n,"load",return_value={}):
            with self.assertRaises(ValueError):
                a.report(a.Path.cwd())

    def test_reject_partial(self):
        now = a.END+20*a.n.MIN
        call = dict(recorded=(a.ENTRY-a.n.MIN).isoformat(),rows=[dict(proxy=s) for s in ("AAPL","GOOGL")])
        records = [call]+[dict(pin=a.PIN,key=k,checked=now.isoformat(),quotes={}) for k in ("first","last")]
        with patch.object(a.n,"load",side_effect=records), patch.object(a.n,"digest",return_value=a.PIN), patch.object(a.n,"utc_now",return_value=now), patch.object(a.Path,"exists",return_value=True), patch.object(a.n,"replay",return_value=dict(entered=1,gap_pp=1)):
            self.assertEqual(a.report(a.Path.cwd()),dict(status="unpaired",entered=1))
