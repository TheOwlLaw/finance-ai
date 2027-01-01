from unittest import TestCase
from analysis.leader_feed import ranks


class FeedTests(TestCase):
    def test_exact_calendar_and_missing_interior(self):
        days = list(range(127))
        plan = dict(kind="momentum",lookback=126,symbols=["SPY","DBC"])
        bars = {s:{d:{"c":100} for d in days} for s in plan["symbols"]}
        self.assertIsNone(ranks(days,bars,plan)[0])
        bars["DBC"][126]["c"] = 102
        winner,lead,_ = ranks(days,bars,plan)
        self.assertEqual(winner,"DBC")
        self.assertAlmostEqual(lead,2)
        del bars["SPY"][44]
        self.assertIsNone(ranks(days,bars,plan))
        with self.assertRaises(ValueError):
            ranks(days[:-1]+[125],bars,plan)
