from unittest import TestCase
from analysis import revision_pair as pair


class RevisionTests(TestCase):
    def test_registration(self):
        record = pair.load(pair.Path("analysis/revision_pair_registration.json"))
        self.assertEqual(pair.digest(record), pair.PIN)
        self.assertFalse(record["plan"]["orders"])
        self.assertEqual(len(record["calendar"]),5)

    def test_annual_scope(self):
        text = ("Fiscal 2027 Financial Outlook\nFull year financial outlook for fiscal 2027.\n"
                "Diluted net earnings per share from continuing operations of $1.20 to $1.40.")
        self.assertEqual(pair.darden(text),("2027",pair.Decimal("1.30")))
        for bad in (text.replace("fiscal 2027","fiscal 2028"),text.replace("1.20","2.20"),text+"\n"+text):
            with self.assertRaises(ValueError):
                pair.darden(bad)

    def test_all_comparators_and_stress(self):
        days = list(range(5))
        prices = {s:{d:dict(o=100,c=100) for d in days} for s in pair.FUNDS}
        prices["DRI"][4]["c"] = 101
        self.assertTrue(pair.score(days,prices,10)["passed"])
        prices["XLY"][4]["c"] = 100.5
        result = pair.score(days,prices,10)
        self.assertGreater(result["excess"]["XLY"],0)
        self.assertFalse(result["passed"])
