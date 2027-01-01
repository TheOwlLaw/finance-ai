import unittest
from datetime import date, timedelta

from analysis.impact_calibration import MINUTE, evaluate, move, stamp


class ImpactCalibrationTests(unittest.TestCase):
    def setUp(self):
        self.days = [dict(date=str(date(2026, 12, 1)+timedelta(days=i)),
                          open="09:30", close="16:00") for i in range(11)]
        self.prices = {}
        for i, day in enumerate(self.days):
            t = stamp(day, "open")+MINUTE
            self.prices[t] = 100
            self.prices[t+240*MINUTE] = 104 if i == 10 else 101
        self.row = ("2026-12-11T14:30:59+00:00", "SPY", 14400, .01, .07)

    def score(self):
        return evaluate([self.row, self.row], self.days, {"SPY": self.prices})

    def test_next_minute_once_and_prior_only(self):
        values, = self.score().values()
        result, = values
        self.assertAlmostEqual(result[0], 0)
        self.assertAlmostEqual(result[1], .03)
        self.assertEqual(result[2], 1)

    def test_sparse_history_and_missing_exit(self):
        for d in self.days[:2]:
            self.prices.pop(stamp(d, "open")+MINUTE)
        self.assertTrue(self.score())
        self.prices.pop(stamp(self.days[2], "open")+MINUTE)
        self.assertFalse(self.score())

    def test_no_close_or_missing_print(self):
        day = self.days[-1]
        self.assertIsNone(move({}, day, MINUTE, 14400))
        day["close"] = "13:31"
        self.assertFalse(self.score())

    def test_forward_registration_and_matching(self):
        from analysis.impact_forward import FUNDS, forecast, score
        bars = dict.fromkeys(FUNDS, self.prices)
        rows = forecast(self.days[:-1], self.days[-1], bars)
        self.assertEqual(len(rows), 4)
        call = dict(day=self.days[-1], registered="2026-12-11T12:00Z", rows=rows)
        result = score(call, bars, [self.row, self.row])
        event = result["report"]["SPY/14400/event"]
        self.assertEqual(event["count"], 1)
        self.assertAlmostEqual(event["median_mae_bp"], 300)
        self.assertAlmostEqual(event["comparator_mae_bp"], 0)
        self.assertNotIn("XLI/14400/event", result["report"])
        call["registered"] = "2026-12-11T14:30Z"
        with self.assertRaises(ValueError):
            score(call, bars, [])
        with self.assertRaises(ValueError):
            forecast(self.days[1:], self.days[-1], bars)
