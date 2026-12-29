from unittest import TestCase
from finance_ai.stop_monitor import monitoring
from finance_ai.timeutils import parse_timestamp


class StopMonitoringTests(TestCase):
    def setUp(self):
        self.days = [dict(date="2026-12-24",open="09:30",close="13:00")]
        self.snap = dict(report=dict(status="armed",first_session="2026-12-23",
                         comparison_status="measured",latest_mark_at="2026-12-24T14:36Z"),
                         plan=dict(initial_cash_each_leg=100,strategy_loss_stop_dollars=25),
                         comparison_marks=[dict(execution_session="2026-12-24",
                         observed_at="2026-12-24T14:"+m+"Z",strategy_equity=98) for m in ("31","36")],
                         blocks=[])

    def check(self,t):
        return monitoring(self.snap,self.days,parse_timestamp("2026-12-24T"+t+"Z"))

    def test_gap_and_stop_distance(self):
        state = self.check("14:41")
        self.assertTrue(state["overdue"])
        self.assertEqual(state["longest"],300)
        self.assertEqual(state["distance"],23)
        self.assertFalse(self.check("14:40")["overdue"])

    def test_early_close_and_new_day(self):
        self.assertIsNone(self.check("18:00"))
        self.snap["comparison_marks"] = []
        self.assertIsNone(self.check("14:36")["distance"])
        self.assertTrue(self.check("14:36")["overdue"])
        self.assertFalse(self.check("14:31")["overdue"])

    def test_unmatched_or_future_data(self):
        self.snap["report"]["comparison_status"]="awaiting_valuation"
        self.assertIsNone(self.check("14:40")["distance"])
        with self.assertRaises(ValueError):
            self.check("14:35")
