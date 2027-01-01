from unittest import TestCase
from analysis.dbc_earlier import select, gap


class EarlierTimingTests(TestCase):
    def test_time_changes_and_missing_data(self):
        days = ["2025-01-06", "2025-07-01"]
        raw = {s: [dict(t=d+"T"+t+":00Z", o=100)
                   for d, times in zip(days, [("14:35","15:30"), ("13:35","14:30")])
                   for t in times] for s in ("DBC","SPY")}
        raw["DBC"][1]["o"] = 99
        raw["DBC"].pop()
        panel = select(raw, days)
        self.assertAlmostEqual(gap(panel[days[0]]), -100)
        self.assertIsNone(gap(panel[days[1]]))
        raw["SPY"].append(raw["SPY"][0])
        with self.assertRaises(ValueError):
            select(raw, days)

    def test_equal_moves(self):
        self.assertAlmostEqual(gap({"DBC09:35":10,"DBC10:30":11,
                                    "SPY09:35":100,"SPY10:30":110}), 0)
