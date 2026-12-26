from datetime import date, timedelta
from unittest import TestCase

from analysis.distribution_rank import rank
from finance_ai.trial_distributions import calculate


class DistributionTests(TestCase):
    def test_payment_after_entry_does_not_make_new_shares_eligible(self):
        orders = [dict(execution_session="2026-12-24", filled_at="2026-12-24T14:36:00Z",
                       side="buy", filled_qty=1, symbol=s, leg=leg)
                  for s, leg in [("DBC", "strategy"), ("SPY", "control")]]
        snapshot = dict(report=dict(comparison_status="measured", excess_return=0),
                        orders=orders, marks=[dict(execution_session="2027-01-29")],
                        plan=dict(initial_cash_each_leg=100))
        actions = [("cash_dividends", dict(id=s, symbol=s, ex_date=ex, payable_date=pay,
                                           special=False, rate=rate))
                   for s, ex, pay, rate in [("DBC", "2026-12-21", "2026-12-28", .86433),
                                            ("SPY", "2026-12-18", "2027-01-29", 2.336525)]]
        result = calculate(snapshot, lambda *_: actions)
        self.assertEqual(result["gross_accruals"], {"strategy": "0", "control": "0"})

    def test_cash_applied_once_and_only_after_start(self):
        days = [(date(2026, 1, 1) + timedelta(days=i)).isoformat() for i in range(127)]
        prices = {"DBC": [dict(t=d+"T15:00:00Z", o=100, c=100) for d in days]}
        actions = [("cash_dividends", dict(symbol="DBC", ex_date=d, id=d, special=False, rate=1))
                   for d in (days[0], days[-1])]
        data = dict(raw=prices, adjusted=prices, actions=actions)
        strategy = dict(lookback=126, kind="momentum", symbols=["DBC"])
        result = rank(data, strategy, days)
        self.assertEqual(result["cash"], ("DBC", {"DBC": 1.0}))
        self.assertEqual(result["raw"][1]["DBC"], 0)
        actions.append(actions[-1])
        with self.assertRaises(ValueError):
            rank(data, strategy, days)
