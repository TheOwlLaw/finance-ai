from unittest import TestCase

from analysis.insider_strength import classify, prior


class InsiderStrengthTests(TestCase):
    def setUp(self):
        self.days = list(range(83))
        self.spy = {i: dict(o=100, c=100) for i in self.days}
        self.stock = {i: dict(o=100, c=101+i) for i in self.days}

    def test_filing_and_future_prices_excluded(self):
        self.stock[21]["c"] = 1
        self.assertEqual(classify(self.stock, self.spy, self.days, 21), "leader")
        self.assertEqual(classify(self.stock, self.spy, self.days, 22), "other")
        self.assertEqual(classify(self.spy, self.spy, self.days, 21), "other")

    def test_incomplete_history(self):
        self.assertEqual(classify(self.stock, self.spy, self.days, 20), "unknown")
        del self.stock[5]
        self.assertEqual(classify(self.stock, self.spy, self.days, 21), "unknown")

    def test_control_ends_before_signal_and_skips_one_day(self):
        self.stock[21]["o"] = 1
        self.stock[42]["c"] = 1
        values = list(prior(self.stock, self.spy, self.days, 63, 10))
        self.assertEqual(len(values), 1)
        self.assertAlmostEqual(values[0], 1.42 * 9990 / 10010 - 1)
        self.assertEqual(list(prior(self.stock, self.spy, self.days, 62, 10)), [])
