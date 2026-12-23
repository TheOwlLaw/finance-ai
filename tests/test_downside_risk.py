from unittest import TestCase
from unittest.mock import patch

from analysis.downside_risk import path, stress


class RiskTest(TestCase):
    def setUp(self):
        self.days = list(range(42))
        self.p = {s: {d: dict(o=100, c=100) for d in self.days} for s in ("SPY","QQQ")}

    def test_peak_and_recovery_in_same_block(self):
        self.p["QQQ"][5]["c"] = 120
        self.p["QQQ"][6]["c"] = 90
        result, dd = path(self.days, self.p, ["QQQ","QQQ"], 10)
        self.assertAlmostEqual(dd, -.25)
        self.assertAlmostEqual(result, 999/1001-1)

    def test_switch_uses_open_and_two_round_trips(self):
        self.p["QQQ"][21]["o"] = 110
        self.p["SPY"][21]["o"] = 80
        result, _ = path(self.days, self.p, ["QQQ","SPY"], 10)
        self.assertAlmostEqual(result, 110/80*(999/1001)**2-1)

    @patch("analysis.downside_risk.replay")
    def test_removing_one_winner_can_erase_lead(self, replay):
        replay.return_value = dict(start=0, end=41, picks=["QQQ","SPY"], rule=.1, spy=0)
        self.p["QQQ"][21]["o"] = 110
        result = stress(self.days, self.p, 0, 42, 0, 0)
        self.assertEqual(result["removed"], 0)
        self.assertAlmostEqual(result["stressed"], 0)
