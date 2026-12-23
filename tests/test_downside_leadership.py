from unittest import TestCase

from analysis.downside_leadership import signal


class DownsideTests(TestCase):
    def setUp(self):
        self.days = list(range(66))
        self.prices = {s: {d: {"c": 100} for d in self.days} for s in ("SPY", "QQQ")}

    def test_only_declines_known_by_close(self):
        self.prices["SPY"][62]["c"] = 98
        self.prices["QQQ"][62]["c"] = 99
        self.prices["QQQ"][63]["c"] = 80
        self.prices["SPY"][64]["c"] = 99
        self.prices["QQQ"][64]["c"] = 60
        pick, gap = signal(self.days, self.prices, 63)
        self.assertEqual(pick, "QQQ")
        self.assertAlmostEqual(gap, .01)
        self.assertEqual(signal(self.days, self.prices, 64)[0], "SPY")

    def test_expiration_and_short_history(self):
        self.prices["SPY"][0]["c"] = 110
        self.assertEqual(signal(self.days, self.prices, 63)[0], "QQQ")
        self.assertEqual(signal(self.days, self.prices, 64), ("SPY", 0))
        with self.assertRaises(ValueError):
            signal(self.days, self.prices, 62)
