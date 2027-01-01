from unittest import TestCase
from analysis.commodity_switch import choices, first_signal, simulate


class SwitchTests(TestCase):
    def test_filter(self):
        self.assertEqual(choices("DBC", 0, 0)["confirmed"], "DBC")
        for pick, equity, credit in [(None, -1, 1), ("QQQ", -1, 1), ("DBC", 1, 1), ("DBC", -1, -1)]:
            self.assertEqual(choices(pick, equity, credit)["confirmed"], "SPY")

    def test_locked_and_renewed(self):
        days = list(range(9))
        rules = {d: {"confirmed": "DBC" if d in (1, 2, 4, 8) else "SPY"} for d in days}
        self.assertEqual(first_signal(days, rules, 3),
                         {0: ("SPY", False), 1: ("DBC", False), 4: ("DBC", False),
                          7: ("SPY", False), 8: ("DBC", False)})
        self.assertEqual(first_signal(days[:5], rules, 3),
                         {d: v for d, v in first_signal(days, rules, 3).items() if d < 5})

    def test_switch_costs_and_terminal_mark(self):
        days = list(range(5))
        rules = {d: {"confirmed": "DBC" if d == 1 else "SPY"} for d in days}
        bars = {s: {d: dict(o=1, c=1) for d in days} for s in ("SPY", "DBC")}
        bars["DBC"][4]["o"] = 1.1
        outcome = simulate(days, bars, first_signal(days, rules, 3), 10)
        self.assertEqual(outcome["base"]["trades"], 6)
        self.assertAlmostEqual(outcome["base"]["net"], 1.1*(.999/1.001)**3-1)
