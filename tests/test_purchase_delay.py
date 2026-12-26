from unittest import TestCase
from analysis.purchase_delay import baskets, measure


class DelayedReports(TestCase):
    def test_timing_and_repeat_filter(self):
        calendar = [dict(date="2026-12-"+d,open="09:30") for d in ("17","18","24")]
        def row(s,day,t):
            date = "2026-12-"+day
            return dict(symbol=s,observed=date+"T"+t+"Z",published=date+"T07:00:00Z",url=s)
        rows = [row("A","17","14:15:00"),row("A","18","14:15:00"),
                row("B","17","14:15:01"),row("C","17","13:00:00"),row("A","24","14:15:00")]
        self.assertEqual(baskets(rows[::-1],calendar),
                         {"2026-12-17":["A"],"2026-12-18":["B"],"2026-12-24":["A"]})

    def test_equal_session_weight_and_missing_prices(self):
        groups = {"1":["A","B"],"2":["B"]}
        flat = dict(o=100,c=100)
        prices = {"SPY":{"1":flat,"2":flat},"A":{"1":dict(o=100,c=104)},"B":{"1":flat,"2":flat}}
        result = measure(groups,prices)
        self.assertAlmostEqual(result["mean_pp"],101*.999/1.001-100)
        self.assertAlmostEqual(result["without_best_pp"],100*.999/1.001-100)
        del prices["A"]["1"]
        with self.assertRaises(KeyError):
            measure(groups,prices)
