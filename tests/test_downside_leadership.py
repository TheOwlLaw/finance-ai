from unittest import TestCase

from analysis.downside_leadership import adjusted, signal


class DownsideTests(TestCase):
    def test_adjusted_freezes_prior_fit_and_excludes_future(self):
        days = list(range(191))
        prices = {s: {0: {"c": 100}} for s in ("SPY", "QQQ")}
        for j in days[1:]:
            x = -.01 if j % 2 else .01
            surprise = .002 if j > 126 and x < 0 else 0
            for symbol, change in (("SPY", x), ("QQQ", .001 + 2*x + surprise)):
                prices[symbol][j] = {"c": prices[symbol][j-1]["c"] * (1+change)}
        prices["QQQ"][190]["c"] = 0
        with self.assertRaises(ValueError):
            adjusted(days, prices, 188)
        self.assertEqual(signal(days, prices, 189)[0], "SPY")
        pick, score = adjusted(days, prices, 189)
        self.assertEqual(pick, "QQQ")
        self.assertAlmostEqual(score, .002)
        from analysis.downside_leadership import delayed
        self.assertEqual(delayed(days, prices, 190), (pick, score))

    def test_trial_compares_same_costs(self):
        from analysis.downside_trial import score
        prices = {s: {0: {"o": 100}, 1: {"c": c}} for s, c in (("QQQ", 98), ("SPY", 101))}
        result = score([0, 1], prices, 10)
        self.assertAlmostEqual(result["spy_minus_qqq"], .03*999/1001)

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
