from unittest import TestCase
from analysis.selector_sensitivity import sensitivity


class SensitivityTests(TestCase):
    def setUp(self):
        self.rows = [dict(start=2*i,end=2*i+1,SPY=g) for i,g in enumerate([9,-5,3,4,5,-8])]

    def test_consecutive_windows_only(self):
        stats = sensitivity(self.rows,"SPY")
        self.assertEqual(stats["best1"]["remaining"],-.2)
        self.assertEqual(stats["worst1"]["remaining"],3.2)
        self.assertEqual(stats["best4"],dict(start=0,end=7,remaining=-1.5))
        self.assertEqual(stats["worst4"],dict(start=4,end=11,remaining=2))

    def test_invalid_windows(self):
        with self.assertRaises(ValueError):
            sensitivity(self.rows[:4],"SPY")
        self.rows[1]["start"] = self.rows[0]["end"]
        with self.assertRaises(ValueError):
            sensitivity(self.rows,"SPY")
