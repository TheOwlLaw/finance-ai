from datetime import timedelta
from unittest import TestCase

from analysis.recovered_liquidity import evaluate, times


class RecoveredLiquidityTests(TestCase):
    def setUp(self):
        self.calendar = [dict(date=f"2026-12-{day}", open="09:30", close="16:00")
                         for day in range(14, 19)]
        self.days = {}
        for day in self.calendar:
            pair = self.days[day["date"]] = {}
            for label, when in times(day).items():
                point = dict(bid=100, ask=100.01, time=(when-timedelta(seconds=1)).isoformat())
                pair[label] = {"ABC": dict(point), "SPY": dict(point)}
        self.data = dict(asset=dict(symbol="ABC", tradable=True, fractionable=True), days=self.days)

    def test_require_same_session(self):
        for i, pair in enumerate(self.days.values()):
            if i < 2:
                pair["Entry"]["ABC"]["ask"] = 102
            if i >= 3:
                pair["Exit"]["ABC"] = dict(error="missing")
        row = evaluate("ABC", self.data, self.calendar)
        self.assertEqual((row["Entry"], row["Exit"], row["Passes"]), (3, 3, 1))
        self.assertNotEqual(row["Result"], "Review")

    def test_pass_and_wrong_day(self):
        self.assertEqual(evaluate("ABC", self.data, self.calendar)["Result"], "Review")
        self.days["2026-12-18"]["Entry"] = self.days["2026-12-17"]["Entry"]
        with self.assertRaises(ValueError):
            evaluate("ABC", self.data, self.calendar)
