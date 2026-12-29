from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
from analysis.trial_first_close import Path, TRIAL, reference, publish, parse_timestamp


class ClosingTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        day = dict(date="2026-12-24",open="09:30",close="13:00")
        publish(self.root/"research_runs/initial-coverage-calendar.json",
                dict(trial=TRIAL,armed="a",sessions=[day]))
        orders = [dict(execution_session=day["date"],leg=leg,client_order_id=leg,symbol=s,status="filled",
                       filled_qty=.9,filled_avg_price=100,filled_at="2026-12-24T14:37Z",side="buy")
                  for leg,s in (("strategy","DBC"),("control","SPY"))]
        self.snap = dict(report=dict(armed_at="a",first_session=day["date"]),orders=orders,
                         plan=dict(strategy=dict(symbols=["SPY","DBC"]),initial_cash_each_leg=100,
                                   cost_bps_each_fill=10,max_quote_age_seconds=15,
                                   max_mark_skew_seconds=10,max_spread_bps=15))
        self.now = parse_timestamp("2026-12-24T18:16Z")
        self.market = Mock(feed="sip")
        self.rows = [dict(quotes=[dict(t="2026-12-24T17:59:54Z",bp=p-.01,ap=p+.01,
                                       bs=1,**{"as":1})]) for p in (102,101)]
        self.market._get.side_effect = self.rows

    def test_early_close_costs_and_binding(self):
        r = reference(self.root,self.snap,self.now,self.market)
        self.assertAlmostEqual(r["equity"]["strategy"],101.71)
        self.assertAlmostEqual(r["gap_pp"],.9)
        self.assertEqual(r,reference(self.root,self.snap,self.now))
        self.snap["orders"][0]["filled_qty"]=.8
        self.assertEqual(reference(self.root,self.snap,self.now)["status"],"awaiting archive")

    def test_pending_unpaired_and_late(self):
        early = parse_timestamp("2026-12-24T18:10Z")
        self.assertEqual(reference(self.root,self.snap,early,self.market)["status"],"waiting for delayed quotes")
        self.snap["orders"][0]["filled_at"]="2026-12-24T17:59:56Z"
        self.assertEqual(reference(self.root,self.snap,self.now,self.market)["status"],"unsupported fill history")
        self.snap["orders"].pop(0)
        self.assertEqual(reference(self.root,self.snap,self.now,self.market)["status"],"no paired fills")
        self.market._get.assert_not_called()

    def test_skew(self):
        self.rows[1]["quotes"][0]["t"]="2026-12-24T17:59:41Z"
        self.assertEqual(reference(self.root,self.snap,self.now,self.market)["status"],"missing aligned quotes")
