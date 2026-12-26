from unittest import TestCase
from analysis.momentum_hold import returns


class Holds(TestCase):
    def setUp(self):
        self.prices = dict(DBC=[99, 100], SPY=[99, 100])
        self.action = dict(id="a", symbol="DBC", ex_date="2026-12-21", rate=1, special=False)

    def calculate(self, actions):
        return returns("2026-12-18", "2026-12-21", self.prices, self.prices, actions, 10)

    def test_cash_accrual_not_charged_exit_fee(self):
        result = self.calculate([("cash_dividends", self.action)])
        self.assertAlmostEqual(result["SPY"], 100*(99*.999/100.1-1))
        self.assertAlmostEqual(result["DBC"]-result["SPY"], 100/100.1)

    def test_no_entry_day_accrual(self):
        self.action["ex_date"] = "2026-12-18"
        self.assertEqual(self.calculate([("cash_dividends", self.action)]), self.calculate([]))

    def test_reject_duplicate_or_unsupported(self):
        for actions in ([("cash_dividends", self.action)]*2, [("split", self.action)]):
            with self.assertRaises(ValueError):
                self.calculate(actions)
