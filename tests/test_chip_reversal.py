from unittest import TestCase
from analysis.chip_reversal import samples, summarize, disjoint, FUNDS


class ReversalTests(TestCase):
    def test_earliest_qualifying_start_locks_next_four_days(self):
        days = list(range(15))
        prices = {s:{d:dict(o=100,c=100) for d in days} for s in FUNDS}
        for i in (1, 2, 5, 6, 11):
            prices["NVDA"][i]["c"] = 107
        rows = list(disjoint(days, prices, {"SOXX":.02, "SPY":.04}))
        self.assertEqual([r["first"] for r in rows], [1, 6])

    def test_open_gap_excluded_from_later_trade(self):
        days = list(range(5))
        prices = {s:{day:dict(o=100,c=100) for day in days} for s in FUNDS}
        prices["NVDA"][0]["c"] = 105
        prices["NVDA"][1]["o"] = 90
        prices["NVDA"][4]["c"] = 99
        row, = samples(days, prices)
        self.assertTrue(row["reversed"])
        result = summarize([row], row["lead"])
        self.assertEqual(result["beat_both_later"], 1)
        self.assertEqual(result["reversed"], 1)
        self.assertEqual(summarize([row], dict(row["lead"], SOXX=.1)), {"n":0})

    def test_requires_strict_first_day_lead_and_complete_block(self):
        days = list(range(9))
        prices = {s:{day:dict(o=100,c=100) for day in days} for s in FUNDS}
        row, = samples(days, prices)
        self.assertEqual(row["first"], 4)
        self.assertEqual(summarize([row], row["lead"]), {"n":0})

    def test_second_day_filter_and_later_open(self):
        days = list(range(5))
        prices = {s:{d:dict(o=100,c=100) for d in days} for s in FUNDS}
        prices["NVDA"][1]["c"] = 106
        prices["NVDA"][2]["o"] = 110
        prices["NVDA"][4]["c"] = 101
        threshold = {"SPY":.04, "SOXX":.03}
        self.assertFalse(list(disjoint(days,prices,threshold)))
        row, = disjoint(days,prices,threshold,observed=2)
        self.assertFalse(row["reversed"])
        self.assertAlmostEqual(row["remaining"]["SPY"],(101/110-1)*9990/10010)
        with self.assertRaises(ValueError):
            list(samples(days,prices,observed=5))
