from unittest import TestCase
from finance_ai.trial_pending import pending_decision


class PendingTests(TestCase):
    def setUp(self):
        books = dict(strategy=dict(positions={"DBC":0.25}),control=dict(positions={}))
        self.data = dict(report=dict(status="armed",books=books),plan=dict(benchmark="SPY"),
                         decision=dict(execution_session="2026-12-29",target="DBC",status="planned"),
                         orders=[dict(leg="control",execution_session="2026-12-29",
                                      side="buy",symbol="SPY",status="unknown")])

    def test_unconfirmed_and_expired_are_distinct(self):
        message,rows = pending_decision(self.data)
        self.assertIn("Only one",message)
        self.assertEqual(rows[0]["Recorded holdings"],"DBC 0.25")
        self.assertIn("Awaiting broker",rows[1]["Latest order"])
        self.data["orders"][0]["status"]="local_expired"
        self.data["decision"]["status"]="missed_window"
        message,rows = pending_decision(self.data)
        self.assertIn("window missed",message)
        self.assertIn("before submission",rows[1]["Latest order"])

    def test_cash_target_and_prior_order(self):
        self.data["decision"]["target"]=None
        self.data["orders"][0]["execution_session"]="2026-12-28"
        message,rows = pending_decision(self.data)
        self.assertNotIn("Only one",message)
        self.assertEqual(rows[0]["Target"],"Cash")
        self.assertIn("No order",rows[1]["Latest order"])

    def test_clears_on_stop_or_completion(self):
        self.data["report"]["status"]="stopping"
        self.assertIsNone(pending_decision(self.data))
        self.data["report"]["status"]="armed"
        self.data["decision"]["status"]="completed"
        self.assertIsNone(pending_decision(self.data))
