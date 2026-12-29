from unittest import TestCase
from analysis.disclosed_fresh import START, STOP, baskets, timedelta


class FreshTests(TestCase):
    def test_cutoff_and_duplicates(self):
        def item(symbol,t):
            return dict(symbol=symbol,published=t,received=t,reported_name="Rep. Doe",source="https://example.org/"+symbol)
        first = item("ABC",START)
        later = item("DEF",START+timedelta(seconds=1))
        repeated = item("ABC",START+timedelta(days=6))
        expired = item("ABC",START+timedelta(days=7))
        result = baskets([later,repeated,expired,first],STOP)
        self.assertEqual(list(result),["2026-12-29","2026-12-30","2027-01-05"])
        self.assertEqual(result["2026-12-29"][0][0],"ABC")

    def test_age_and_future(self):
        t = START+timedelta(hours=6)
        valid = dict(symbol="XYZ",published=START,received=t,reported_name="Rep. Doe",source="a")
        self.assertEqual(len(baskets([valid],t)),1)
        self.assertFalse(baskets([valid],START))
        self.assertFalse(baskets([dict(valid,received=t+timedelta(seconds=1))],STOP))
        self.assertFalse(baskets([dict(valid,symbol="SPY")],STOP))
