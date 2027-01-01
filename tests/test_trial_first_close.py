import json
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
        for order in orders:
            order["broker_order_id"] = order["leg"]
            order["raw_json"] = json.dumps(dict(order,id=order["leg"]))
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
        order = self.snap["orders"][0]
        order["filled_qty"]=.8
        order["raw_json"]=json.dumps(dict(json.loads(order["raw_json"]),filled_qty=.8))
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

    def test_partial_cancellation_keeps_cash(self):
        order = self.snap["orders"][0]
        order.update(status="canceled",filled_qty=.4)
        order["raw_json"] = json.dumps(dict(order,id="strategy",canceled_at="2026-12-24T14:40Z"))
        result = reference(self.root,self.snap,self.now,self.market)
        self.assertEqual(result["partial_legs"],["strategy"])
        self.assertAlmostEqual(result["equity"]["strategy"],100.76)
        self.assertAlmostEqual(result["gap_pp"],-.05)
        allocation = result["allocation"]
        self.assertTrue(allocation["reversal"])
        self.assertAlmostEqual(allocation["full_gap"],1/1.001)
        self.assertAlmostEqual(allocation["change"],-.05-1/1.001)
        self.assertAlmostEqual(allocation["rows"][0]["Cash ($)"],59.96)

    def test_first_partial_does_not_prove_terminal_quantity(self):
        order = self.snap["orders"][0]
        order["raw_json"] = json.dumps(dict(order,id="strategy",filled_at=None))
        order["updated_at"] = "2026-12-24T18:30Z"
        self.assertEqual(reference(self.root,self.snap,self.now,self.market)["status"],"unverified completion time")
        order["updated_at"] = "2026-12-24T14:45Z"
        order["filled_qty"] = .3
        with self.assertRaises(ValueError):
            reference(self.root,self.snap,self.now,self.market)
        self.market._get.assert_not_called()

    def test_reject_changed_archive(self):
        reference(self.root,self.snap,self.now,self.market)
        path, = self.root.glob("research_runs/trial-first-close-v1/*.json")
        saved = json.loads(path.read_text())
        saved["payload"]["quotes"]["DBC"]["bid"] += .001
        path.write_text(json.dumps(saved))
        with self.assertRaisesRegex(ValueError,"Archive mismatch"):
            reference(self.root,self.snap,self.now)

    def test_breakdown_reconciles_both_legs(self):
        from analysis.trial_first_close import attribution
        from finance_ai.trial_fill_sip import compare
        estimate = reference(self.root,self.snap,self.now,self.market)
        self.assertEqual(attribution(self.root,self.snap,estimate,self.now),[])
        market = Mock(feed="sip")
        market._get.side_effect = [dict(quotes=[dict(t="2026-12-24T14:36:59Z",bp=p-.01,ap=p+.01,
                                              bs=1,**{"as":1})]) for p in (99.98,100.01)]
        compare(self.root,self.snap,self.now,market)
        rows = attribution(self.root,self.snap,estimate,self.now)
        self.assertAlmostEqual(rows[0]["Difference (pp)"],.927)
        self.assertAlmostEqual(rows[1]["Difference (pp)"],-.027)
        self.assertAlmostEqual(rows[2]["Strategy (pp)"],-.09)
        self.assertAlmostEqual(sum(r["Difference (pp)"] for r in rows),estimate["gap_pp"])
        estimate["partial_legs"] = ["strategy"]
        self.assertFalse(attribution(self.root,self.snap,estimate,self.now))
        estimate["partial_legs"] = []
        estimate["marks"]["DBC"] += .01
        with self.assertRaisesRegex(ValueError,"Unreconciled"):
            attribution(self.root,self.snap,estimate,self.now)

    def test_later_control_separates_timing(self):
        from analysis.trial_first_close import attribution, common_entry
        from finance_ai.trial_fill_sip import compare
        control = self.snap["orders"][1]
        control["filled_at"] = "2026-12-24T14:38Z"
        control["raw_json"] = json.dumps(dict(control,id="control"))
        estimate = reference(self.root,self.snap,self.now,self.market)
        market = Mock(feed="sip")
        def quote(price,minute):
            return dict(quotes=[dict(t=f"2026-12-24T14:{minute}:59Z",bp=price-.01,ap=price+.01,
                                     bs=1,**{"as":1})])
        market._get.side_effect = [quote(100,36),quote(100,37),quote(100,36),quote(99.5,36)]
        compare(self.root,self.snap,self.now,market)
        common_entry(self.root,self.snap["orders"],self.snap["plan"],self.now,market)
        rows = attribution(self.root,self.snap,estimate,self.now)
        self.assertEqual(rows[1]["Component"],"Entry timing")
        self.assertAlmostEqual(rows[1]["SPY (pp)"],-.45)
        self.assertAlmostEqual(rows[0]["Difference (pp)"],.45)
        self.assertAlmostEqual(sum(r["Difference (pp)"] for r in rows),.9)
        market._get.assert_called()
        self.assertIn("14%3A36%3A59",market._get.call_args.args[0])

    def test_common_entry_delay_and_missing_quote(self):
        from analysis.trial_first_close import common_entry
        args = (self.root,self.snap["orders"],self.snap["plan"])
        early = parse_timestamp("2026-12-24T14:52:59Z")
        self.assertIsNone(common_entry(*args,early,self.market))
        self.market._get.assert_not_called()
        self.market._get.side_effect = [dict(quotes=[])]
        self.assertIsNone(common_entry(*args,self.now,self.market))
        self.assertFalse((self.root/"research_runs/first-paired-entry-v1").exists())

    def test_idle_cash_cushions_losses(self):
        from analysis.trial_first_close import cash_effect
        books = dict(strategy={"cash":50},control={"cash":0})
        result = cash_effect(books,dict(strategy=98,control=97),100)
        self.assertEqual(result["full_gap"],-1)
        self.assertEqual(result["change"],2)
        self.assertTrue(result["reversal"])
        books["strategy"]["cash"] = 100
        with self.assertRaises(ValueError):
            cash_effect(books,dict(strategy=100,control=97),100)

    def test_rotation_missed_entry_and_interruption(self):
        from analysis.trial_first_close import digest
        from unittest.mock import patch
        def compare():
            return reference(self.root,self.snap,self.now,self.market,rotation=True)
        self.assertIn("not recorded",compare()["status"])
        days = [dict(date=d,open="09:30",close="16:00") for d in ("2026-12-29","2027-01-28")]
        self.snap["report"]["first_session"] = days[0]["date"]
        for order in self.snap["orders"]:
            order.update(execution_session="2026-12-29",filled_at="2026-12-29T14:36Z")
            order["raw_json"] = json.dumps(dict(order,id=order["leg"]))
        from analysis import trial_first_close as module
        original = module.load
        def read(path):
            if path.name=="initial-coverage-calendar.json":
                return dict(trial=TRIAL,armed="a",sessions=days)
            return original(path)
        self.now = parse_timestamp("2027-01-28T21:15Z")
        with patch.object(module,"load",side_effect=read):
            with self.assertRaises(ValueError):
                compare()
            with patch.object(module,"ROTATION_PIN",digest(days)):
                self.assertIn("paired entry verified",compare()["status"])
                self.market._get.assert_not_called()
                self.now = parse_timestamp("2027-01-28T21:16Z")
                for row in self.rows:
                    row["quotes"][0]["t"]="2027-01-28T20:59:54Z"
                self.market.corporate_actions.return_value = [("cash_dividends",dict(
                    symbol="SPY",id="one",ex_date="2027-01-05",rate=2,special=False))]
                self.assertAlmostEqual(compare()["gap_pp"],.9)
                replay = reference(self.root,self.snap,self.now,rotation=True)
                self.assertAlmostEqual(replay["distributions"]["gap_pp"],-.9)
                self.assertAlmostEqual(compare()["gap_pp"],.9)
                self.market.corporate_actions.assert_called_once()
                self.now += module.timedelta(days=1)
                self.market.corporate_actions.return_value = [("splits",dict(symbol="DBC",id="two"))]
                self.assertEqual(compare()["status"],"corporate action requires review")
                self.snap["orders"].append(dict(status="filled",filled_qty=.9,side="sell",
                                                execution_session="2027-01-05"))
                self.assertIn("holdings changed",compare()["status"])

class SelectorQuoteTests(TestCase):
    def test_earlier_fill_ask_to_bid_and_cache(self):
        from analysis.trial_first_close import selector_quotes
        from unittest.mock import patch
        from datetime import timedelta
        market = Mock(feed="sip")
        day = "2026-12-29"
        snap = dict(plan=dict(max_quote_age_seconds=15,max_spread_bps=15,max_mark_skew_seconds=10,cost_bps_each_fill=10),
                    orders=[dict(leg=leg,symbol=s,side="buy",status="filled",execution_session=day,filled_qty=1,
                                 filled_at=day+"T14:37:0"+sec+"Z")
                            for leg,s,sec in [("strategy","DBC","5"),("control","SPY","1")]])
        estimate = dict(status="measured",session=day,partial_legs=[])
        def quotes(m,at,limits,symbols):
            return {s:dict(time=(at-timedelta(seconds=1)).isoformat(),bid=price,ask=price+.01)
                    for s in symbols for price in [102 if s=="QQQ" and at.hour==20 else 100]}
        with TemporaryDirectory() as tmp, patch("analysis.trial_first_close.boundary",side_effect=quotes) as fetch:
            now = parse_timestamp(day+"T21:16Z")
            rows = selector_quotes(Path(tmp),snap,estimate,now,market)
            self.assertEqual(len(rows),1)
            self.assertEqual(fetch.call_args_list[0].args[1],parse_timestamp(day+"T14:37:01Z"))
            self.assertAlmostEqual(rows[0]["QQQ vs SPY (pp)"],200/100.01*.999/1.001)
            self.assertEqual(selector_quotes(Path(tmp),snap,estimate,now),rows)
            later = parse_timestamp("2027-01-28T21:16Z")
            self.assertEqual(len(selector_quotes(Path(tmp),snap,estimate,later,market)),2)
            estimate["partial_legs"] = ["strategy"]
            self.assertEqual(selector_quotes(Path(tmp),snap,estimate,later,market),[])
