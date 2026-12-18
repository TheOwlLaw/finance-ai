import unittest

from analysis.afternoon_margin import choose, report


class MarginTests(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual([choose(i) for i in range(12)],
                         ["QQQ"] * 5 + ["SPY"] * 2 + ["RSP"] * 5)
        for bad in (-1, 12, 5.5, True):
            with self.assertRaises(ValueError):
                choose(bad)

    def test_unchanged_days_count_in_average(self):
        rows = [dict(status="measured", leaders=i, target=target,
                     returns=dict(SPY=0, QQQ=-.001, RSP=.002))
                for i, target in [(5, "QQQ"), (6, "RSP"), (7, "RSP")]]
        result = report(rows)
        self.assertEqual(result["improved"], 1)
        self.assertEqual(result["switches"], 2)
        self.assertAlmostEqual(result["lift"], -10 / 3)
        self.assertAlmostEqual(result["lift_without_best"], -10)
        with self.assertRaises(ValueError):
            report(rows + [dict(status="unavailable")])
