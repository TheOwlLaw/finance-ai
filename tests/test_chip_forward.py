from unittest import TestCase
from analysis.chip_forward import FUNDS, score


class ChipForward(TestCase):
    def test_only_final_window_can_confirm(self):
        days = list(range(5))
        prices = {s: {d: {"o": 100, "c": 100} for d in days} for s in FUNDS}
        for row in prices["NVDA"].values():
            row["c"] = 97
        self.assertIsNone(score(days[:-1], prices, 10)["trails_both"])
        self.assertTrue(score(days, prices, 10)["trails_both"])
        prices["SOXX"][4]["c"] = 97
        self.assertFalse(score(days, prices, 10)["trails_both"])
        prices["SOXX"][4]["c"] = 96
        self.assertFalse(score(days, prices, 10)["trails_both"])
        self.assertAlmostEqual(score(days, prices, 10)["returns"]["SPY"], 9990/10010-1)
