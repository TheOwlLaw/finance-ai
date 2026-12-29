import unittest
from unittest.mock import Mock
from finance_ai.paper_crosscheck import check


class PaperCrosscheck(unittest.TestCase):
    def setUp(self):
        self.order = dict(client_order_id="a",broker_order_id="b",leg="control",symbol="SPY",
                          side="buy",filled_qty=1,filled_avg_price=10,status="filled",
                          filled_at="2026-12-29T15:00:00.000001Z",execution_session="2026-12-29")
        self.snap = dict(orders=[self.order],report=dict(books={
            "strategy":dict(positions={"SPY":.3}),"control":dict(positions={"SPY":1})}))
        self.broker = Mock(spec=["order_by_client_id","positions","open_orders"])
        self.fill = dict(self.order,id="b",filled_at="2026-12-29T15:00:00.0000008Z")
        self.broker.order_by_client_id.return_value = self.fill
        self.broker.positions.return_value = [dict(symbol="SPY",qty="1.300000000")]
        self.broker.open_orders.return_value = [dict(symbol="OTHER")]

    def test_shared_holding_and_time_rounding(self):
        self.assertTrue(check(self.snap,self.broker)["ok"])

    def test_fill_disagreement(self):
        for key,value in [("id","wrong"),("filled_avg_price",11),("filled_qty",2),
                          ("filled_at","2026-12-29T15:00:00.000005Z"),("side","sell")]:
            self.broker.order_by_client_id.return_value = self.fill | {key:value}
            self.assertFalse(check(self.snap,self.broker)["ok"])

    def test_open_order(self):
        self.broker.open_orders.return_value = [dict(symbol="SPY")]
        self.assertFalse(check(self.snap,self.broker)["ok"])

    def test_missing_position(self):
        self.broker.positions.return_value = []
        self.assertFalse(check(self.snap,self.broker)["ok"])

    def test_pending(self):
        self.order["status"] = "new"
        with self.assertRaises(ValueError):
            check(self.snap,self.broker)
        self.broker.order_by_client_id.assert_not_called()


class Prices(unittest.TestCase):
    def setUp(self):
        from unittest.mock import MagicMock
        from finance_ai.timeutils import utc_now
        self.now = utc_now()
        self.books = dict(strategy=dict(cash=1,positions={"DBC":2}),control=dict(cash=0,positions={"SPY":1}))
        self.snap = dict(report=dict(trial_id="trial",latest_mark_at=self.now.isoformat(),books=self.books))
        self.db = MagicMock()
        self.query = self.db.connect.return_value.__enter__.return_value.execute.return_value
        self.payload = dict(books=self.books,quotes={s:dict(mid=10,observed_at=self.now.isoformat())
                                                   for s in ("DBC","SPY")})

    def run_check(self,total=21):
        import json
        from finance_ai.paper_crosscheck import explain
        self.query.fetchone.return_value = (json.dumps(self.payload),total,10)
        return explain(self.snap,self.db,dict(DBC="9.95",SPY="10.01"),self.now)

    def test_dollars(self):
        rows = self.run_check()
        self.assertEqual([r["Value change ($)"] for r in rows],[-.1,.01])

    def test_inconsistent_equity(self):
        self.assertEqual(self.run_check(22),[])

    def test_changed_holding(self):
        self.payload["books"] = {}
        self.assertEqual(self.run_check(),[])

    def test_future_quote(self):
        from datetime import timedelta
        self.payload["quotes"]["DBC"]["observed_at"] = (self.now+timedelta(seconds=1)).isoformat()
        self.assertEqual(self.run_check(),[])
