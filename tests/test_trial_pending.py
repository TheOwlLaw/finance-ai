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


class SharedExposureTests(TestCase):
    def setUp(self):
        books = dict(strategy=dict(cash=75,positions={"DBC":1}),
                     control=dict(cash=0,positions={"SPY":1}))
        fills = [dict(leg=leg,side="buy",symbol=s,filled_qty=1,status=status,
                      filled_at="2026-12-29T14:36Z")
                 for leg,s,status in [("strategy","DBC","canceled"),("control","SPY","filled")]]
        marks = [dict(observed_at="2026-12-29T14:37Z",strategy_equity=100,control_equity=100),
                 dict(observed_at="2026-12-29T14:38Z",strategy_equity=101,control_equity=102)]
        self.data = dict(report=dict(comparison_status="measured",books=books),
                         plan=dict(initial_cash_each_leg=100),orders=fills,comparison_marks=marks)

    def test_partial_changes_leader(self):
        from finance_ai.trial_pending import shared_exposure
        result = shared_exposure(self.data)
        self.assertTrue(result["partial"])
        self.assertTrue(result["reversal"])
        self.assertAlmostEqual(result["actual"],-1)
        self.assertAlmostEqual(result["equal"],.5)
        self.assertAlmostEqual(result["size_effect"],-1.5)

    def test_measure_only_unchanged_positions(self):
        from finance_ai.trial_pending import shared_exposure
        for key,value in [("side","sell"),("status","partially_filled"),
                          ("filled_at","2026-12-29T14:38Z"),("filled_qty",0)]:
            original = self.data["orders"][0]
            self.data["orders"][0] = {**original,key:value}
            self.assertIsNone(shared_exposure(self.data))
            self.data["orders"][0] = original
        self.data["comparison_marks"].pop()
        self.assertIsNone(shared_exposure(self.data))

    def test_no_size_effect_when_equal(self):
        from finance_ai.trial_pending import shared_exposure
        self.data["report"]["books"]["strategy"]["cash"] = 0
        self.data["orders"][0]["status"] = "filled"
        result = shared_exposure(self.data)
        self.assertFalse(result["partial"])
        self.assertAlmostEqual(result["size_effect"],0)
