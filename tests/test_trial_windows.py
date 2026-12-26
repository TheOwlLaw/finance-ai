from unittest import TestCase
from analysis.trial_windows import disjoint, windows, stopped


class TrialWindows(TestCase):
    def setUp(self):
        self.days = list("abcdef")
        self.bars = {s: {d: dict(o=1, c=1) for d in self.days} for s in ("DBC", "SPY")}
        self.rules = {d: dict(rotation="SPY", confirmed="SPY") for d in self.days}

    def test_no_signal_and_endpoints(self):
        rows = list(windows(self.days, self.bars, self.rules, 10, 3, 2))
        self.assertEqual(len(rows), 4)
        self.assertEqual([row["start"] for row in disjoint(rows)], ["a", "d"])
        self.assertTrue(all(r["spy"] == r["switch"] and not r["active"] for r in rows))

    def test_late_trigger_and_fresh_start(self):
        self.rules["b"]["confirmed"] = "DBC"
        rows = list(windows(self.days, self.bars, self.rules, 10, 3, 2))
        self.assertTrue(rows[0]["active"])
        self.assertFalse(rows[0]["triggered"])
        self.assertTrue(rows[1]["triggered"])
        self.assertFalse(rows[2]["active"])

    def test_stop_compares_at_same_close(self):
        self.rules["a"]["confirmed"] = "DBC"
        self.bars["DBC"]["b"]["c"] = .75
        self.bars["SPY"]["b"]["c"] = 1.1
        row = next(windows(self.days, self.bars, self.rules, 0, 3, 2))
        n, gap = row["stopped"]["switch"]
        self.assertEqual(n, 2)
        self.assertAlmostEqual(gap, -.35)
        self.assertNotIn("rotation", row["stopped"])
        self.assertEqual(stopped(self.days, self.bars, {"a": (None, False)}, 10, .75), 6)
