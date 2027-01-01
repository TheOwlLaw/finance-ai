from unittest import TestCase
from analysis.purchase_window import gaps, summary


class WindowTests(TestCase):
    def test_grid_before_omission_and_equal_days(self):
        groups = {"one":{"A":{5:100,6:1},"B":{6:3}}, "two":{"C":{5:100,6:0}}}
        self.assertEqual(summary(groups)["average"],1)
        self.assertEqual(summary(groups,"B")["average"],.5)
        self.assertEqual(summary(groups,"B")["minutes"],[6])
        with self.assertRaises(ValueError):
            summary(groups,"C")

    def test_no_shared_time(self):
        with self.assertRaises(ValueError):
            summary({"one":{"A":{5:1},"B":{6:2}}})

    def test_aligned_spy_and_cost(self):
        day = dict(date="2026-12-17",open="09:30")
        a = dict(t="2026-12-17T14:35:00Z",o=80)
        b = dict(t="2026-12-17T14:36:00Z",o=100)
        prices = {s:{day["date"]:{"c":100}} for s in ["A","SPY"]}
        def run(rows):
            return gaps(day,["A"],{"A":rows,"SPY":[b]},prices)["A"]
        self.assertEqual(list(run([a,b])),[6])
        self.assertAlmostEqual(run([a,b])[6],100*(.999/1.001-1))
        with self.assertRaises(ValueError):
            run([a,a])
