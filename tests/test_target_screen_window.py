from datetime import timedelta
from unittest import TestCase

from analysis.target_screen_window import evaluate, stamp


class ScreenWindowTests(TestCase):
    def test_direction_session_and_cutoff(self):
        day = dict(date="2026-12-21", open="09:30", close="16:00")
        ready = stamp(day, "open")
        calls = {(day["date"], "AMD"): (ready, "1", "up"),
                 (day["date"], "DIS"): (ready, "2", "down"),
                 ("2026-12-22", "CAT"): (ready, "3", "down")}
        names = ["AMD", "DIS", "XLK", "XLC", "SPY"]
        daily = {s: [dict(t="2026-12-21T05:00:00Z", o=100, c=101 if s=="DIS" else 100)] for s in names}
        minutes = {s: [dict(t=(ready+timedelta(minutes=i)).isoformat(), o=100)
                       for i in range(5,15)] for s in names}
        result = evaluate(day, calls, minutes, daily)
        self.assertEqual(result["up"]["symbols"], ["AMD"])
        self.assertEqual(result["down"]["symbols"], ["DIS"])
        self.assertAlmostEqual(result["down"]["window_pp"][0], 101*.999/1.001-100)
        self.assertAlmostEqual(result["down"]["window_pp"][0]+result["down"]["cost_pp"], 1)
        calls[day["date"], "AMD"] = ready+timedelta(seconds=1), "1", "up"
        with self.assertRaises(ValueError):
            evaluate(day, calls, minutes, daily)
