from contextlib import contextmanager
from datetime import timedelta
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from finance_ai.execution import PaperExecutionService,PaperRiskLimits
from finance_ai.paper_trial import ProspectivePaperTrial
from finance_ai.storage import Database
from finance_ai.trial_ledger import read_trial_snapshot,request_trial_stop
from finance_ai.trial_monitor import runtime_snapshot
from test_paper_trial import Broker,Market,History,plan,NOW


class TrialMonitorTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name)
        self.db=Database(self.root/'test.sqlite3'); self.db.initialize()
        self.broker=Broker(); executor=PaperExecutionService(self.db,self.broker,Market(self.broker),PaperRiskLimits(200,1000,1000),armed=True)
        self.trial=ProspectivePaperTrial(self.db,executor,History(self.broker),plan())
    def tearDown(self): self.temp.cleanup()

    def test_same_timestamp_fill_correction_requires_new_valuation(self):
        self.trial.arm(NOW)
        self.trial.run_once(NOW)
        self.trial.run_once(NOW)
        self.assertEqual(self.trial.report()['comparison_status'], 'measured')
        with self.db.connect() as c:
            c.execute("UPDATE paper_trial_orders SET filled_avg_price=filled_avg_price-0.25 WHERE leg='strategy'")
        report = self.trial.report()
        self.assertEqual(report['comparison_status'], 'awaiting_valuation')
        self.assertIsNone(report['excess_return'])
        self.trial._mark(NOW, NOW.date().isoformat())
        updated = self.trial.report()
        self.assertEqual(updated['comparison_status'], 'measured')
        self.assertGreater(updated['excess_return'], 0)
        self.assertAlmostEqual(updated['entry_comparison']['initial_gap'],updated['excess_return'])
        snapshot = read_trial_snapshot(self.db,self.trial.trial_id)
        self.assertEqual(snapshot['comparison_marks'],snapshot['marks'][-1:])

    def test_snapshot_matches_execution_report_without_credentials_or_writes(self):
        self.trial.arm(NOW); self.trial.run_once(NOW); self.trial.run_once(NOW)
        original=self.db.connect; queries=[]
        @contextmanager
        def traced():
            with original() as connection:
                connection.set_trace_callback(queries.append)
                yield connection
        with patch.object(self.db,'connect',side_effect=traced):
            snapshot=read_trial_snapshot(self.db,self.trial.trial_id)
        self.assertFalse(any(q.lstrip().upper().startswith(('INSERT','UPDATE','DELETE')) for q in queries))
        self.assertEqual(snapshot['report'],self.trial.report())
        self.assertEqual(snapshot['signal']['target'],'DBC')
        self.assertEqual(len(snapshot['orders']),2)
        self.assertAlmostEqual(snapshot['report']['books']['strategy']['positions']['DBC'],.999)

    def test_stop_request_is_idempotent_and_sends_no_order(self):
        self.trial.arm(NOW)
        self.assertTrue(request_trial_stop(self.db,self.trial.trial_id,'dashboard_stop_request'))
        self.assertFalse(request_trial_stop(self.db,self.trial.trial_id,'another_request'))
        self.assertEqual(self.broker.submit_calls,0)
        snapshot=read_trial_snapshot(self.db,self.trial.trial_id)
        self.assertEqual(snapshot['report']['status'],'stopping')
        self.assertEqual(snapshot['report']['stop_reason'],'dashboard_stop_request')

    def test_one_filled_leg_does_not_publish_a_benchmark_difference(self):
        self.trial.arm(NOW)
        self.broker.timeout_after_submit = True
        with self.assertRaises(TimeoutError):
            self.trial.run_once(NOW)
        original_quote = self.trial.market.latest_quote
        def quote(symbol):
            bid, ask, observed = original_quote(symbol)
            return bid, ask, observed - timedelta(minutes=1) if symbol == 'SPY' else observed
        with patch.object(self.trial.market, 'latest_quote', side_effect=quote):
            self.assertEqual(self.trial.run_once(NOW)['status'], 'risk_gate_blocked')
        snapshot = read_trial_snapshot(self.db, self.trial.trial_id)
        self.assertEqual(snapshot['report']['comparison_status'], 'awaiting_matched_entry')
        self.assertIsNone(snapshot['report']['excess_return'])
        self.assertTrue(snapshot['marks'])
        self.assertFalse(snapshot['comparison_marks'])
        self.trial.run_once(NOW)
        self.trial.run_once(NOW)
        self.assertEqual(self.trial.report()['comparison_status'], 'measured')

    def test_quote_claim_persisted_once_and_side_adjusted(self):
        from finance_ai.trial_ledger import fill_comparison
        self.trial.arm(NOW)
        self.trial.run_once(NOW)
        self.trial.run_once(NOW)
        snapshot = read_trial_snapshot(self.db,self.trial.trial_id)
        self.assertEqual(len(snapshot['orders']),2)
        for row in snapshot['orders']:
            q = row['fill_comparison']
            self.assertAlmostEqual(q['mid_bps'],0)
            self.assertAlmostEqual(q['touch_bps'],10000*(100/100.01-1))
        with self.db.connect() as db:
            quotes = db.execute('SELECT * FROM paper_trial_quotes').fetchall()
        self.assertEqual(len(quotes),2)
        sale = fill_comparison(dict(side='sell',filled_avg_price=99.98,filled_qty=.5),quotes[0])
        self.assertAlmostEqual(sale['mid_bps'],2)
        self.assertGreater(sale['touch_bps'],0)

    def test_execution_costs_weight_partial_orders_and_flag_missing_quotes(self):
        from finance_ai.trial_ledger import execution_costs
        books = {'strategy':dict(modeled_cost=.2),'control':dict(modeled_cost=0)}
        buy = dict(leg='strategy',side='buy',filled_qty=.5,filled_avg_price=101,
                   fill_comparison=dict(bid=99,ask=101))
        sale = dict(buy,side='sell',filled_qty=.25,filled_avg_price=201,
                    fill_comparison=dict(bid=199,ask=201))
        result = execution_costs([buy,sale,dict(buy,filled_qty=0)],books)
        self.assertEqual(result['strategy'],dict(filled=2,covered=2,midpoint_gap=.25,
                                                weighted_bps=25,modeled_cost=.2))
        self.assertIsNone(result['control']['weighted_bps'])
        del sale['fill_comparison']
        partial = execution_costs([buy,sale],books)['strategy']
        self.assertEqual(partial['covered'],1)
        self.assertIsNone(partial['midpoint_gap'])
        self.assertIsNone(partial['weighted_bps'])

    def test_quote_write_failure_rolls_back_claim(self):
        self.trial.arm(NOW)
        with self.db.connect() as db:
            db.execute("""CREATE TRIGGER reject_quote BEFORE INSERT ON paper_trial_quotes
                          BEGIN SELECT RAISE(ABORT,'fixture'); END""")
        import sqlite3
        with self.assertRaises(sqlite3.IntegrityError):
            self.trial.run_once(NOW)
        self.assertEqual(self.broker.submit_calls,0)
        self.assertEqual(self.trial.orders()[0]['status'],'planned')

    def test_same_timestamp_pretrade_mark_is_excluded_and_later_return_rebased(self):
        self.trial.arm(NOW)
        self.trial.run_once(NOW)
        def quote(symbol):
            price = 102 if symbol == 'DBC' else 100
            return price-.01, price+.01, self.broker.now
        with patch.object(self.trial.market, 'latest_quote', side_effect=quote):
            self.trial.run_once(NOW)
        snapshot = read_trial_snapshot(self.db,self.trial.trial_id)
        self.assertEqual(len(snapshot['marks']),2)
        self.assertEqual(len(snapshot['comparison_marks']),1)
        first = snapshot['comparison_marks'][0]
        entry = snapshot['report']['entry_comparison']
        self.assertAlmostEqual(entry['initial_gap'],.01998)
        self.assertIsNone(entry['subsequent_excess'])
        self.assertIsNone(entry['later_gap'])
        self.broker.now = NOW+timedelta(seconds=60)
        self.trial.run_once(self.broker.now)
        report = self.trial.report()
        self.assertAlmostEqual(report['excess_return'],0)
        entry = report["entry_comparison"]
        self.assertAlmostEqual(entry["later_gap"],-.01998)
        self.assertAlmostEqual(entry["initial_gap"]+entry["later_gap"],report["excess_return"])
        self.assertNotAlmostEqual(entry["later_gap"],entry["subsequent_excess"])
        self.assertAlmostEqual(report['entry_comparison']['subsequent_excess'],
                               first['control_equity']/first['strategy_equity']-1)

    def test_delayed_control_fill_uses_later_shared_valuation(self):
        self.trial.arm(NOW)
        self.broker.timeout_after_submit = True
        with self.assertRaises(TimeoutError):
            self.trial.run_once(NOW)
        self.broker.now = NOW+timedelta(seconds=90)
        self.trial.run_once(self.broker.now)
        self.trial.run_once(self.broker.now)
        report = self.trial.report()
        self.assertEqual(report['first_fill_skew_seconds'],90)
        self.assertIsNone(report['entry_comparison']['subsequent_excess'])
        self.assertEqual(self.broker.submit_calls,2)

    def test_completed_cash_decision_has_measurable_spy_control(self):
        with patch('finance_ai.paper_trial.choose_target', return_value=None):
            self.trial.arm(NOW)
        self.trial.run_once(NOW)
        self.trial.run_once(NOW)
        report = self.trial.report()
        self.assertEqual(report['comparison_status'], 'measured')
        self.assertEqual(report['returns_after_modeled_costs']['strategy'], 0)
        self.assertGreater(report['excess_return'], 0)
        self.assertIsNone(report['first_fill_skew_seconds'])
        self.assertAlmostEqual(report['entry_comparison']['initial_gap'],report['excess_return'])

    def test_missing_and_tampered_trial_do_not_fabricate_results(self):
        self.assertEqual(read_trial_snapshot(self.db,'missing')['report'],{'status':'not_armed'})
        self.trial.arm(NOW)
        with self.db.connect() as c:
            c.execute("UPDATE paper_trials SET plan_json='{}'")
        with self.assertRaises(ValueError): read_trial_snapshot(self.db,self.trial.trial_id)

    def runtime_files(self,age=0):
        logs=self.root/'logs'; logs.mkdir(exist_ok=True)
        output=logs/'worker.log'; output.write_text(json.dumps({'paper':{'status':'ok'},'prospective_trial':{'status':'waiting_market_open'}})+'\n')
        stamp=(NOW-timedelta(seconds=age)).timestamp(); os.utime(output,(stamp,stamp))
        session=logs/'session.json'; session.write_text(json.dumps({'process_id':1234,'started_at_utc':NOW.isoformat(),'project':str(self.root),'stdout':str(output)}))
        return session

    def test_recent_log_is_not_evidence_of_a_live_process(self):
        session=self.runtime_files()
        snapshot=runtime_snapshot(session,self.root,NOW,probe=lambda *_:{'alive':False,'reason':'Process exited.'})
        self.assertEqual(snapshot['status'],'stopped')
        self.assertIsNone(snapshot['cycle'])

    def test_alive_process_with_old_cycle_is_delayed_not_stopped(self):
        session=self.runtime_files(age=600)
        snapshot=runtime_snapshot(session,self.root,NOW,probe=lambda *_:{'alive':True,'reason':'Verified.'})
        self.assertEqual(snapshot['status'],'cycle_delayed')
        self.assertTrue(snapshot['alive'])

    def test_unknown_identity_never_becomes_verified_running(self):
        session=self.runtime_files()
        snapshot=runtime_snapshot(session,self.root,NOW,probe=lambda *_:{'alive':None,'reason':'Access denied.'})
        self.assertEqual(snapshot['status'],'unverified')
        verified=runtime_snapshot(session,self.root,NOW,probe=lambda *_:{'alive':True,'reason':'Verified.'})
        self.assertEqual(verified['status'],'running')

    def test_paths_outside_project_logs_are_not_read(self):
        session=self.runtime_files()
        metadata=json.loads(session.read_text()); metadata['stdout']=str(self.root/'private.txt'); session.write_text(json.dumps(metadata))
        probe=unittest.mock.Mock()
        snapshot=runtime_snapshot(session,self.root,NOW,probe=probe)
        self.assertEqual(snapshot['status'],'unknown'); probe.assert_not_called()


if __name__=='__main__': unittest.main()


class GapAttribution(unittest.TestCase):
    def test_costs_have_correct_sign_and_reconcile(self):
        from finance_ai.trial_ledger import gap_attribution
        costs = dict(strategy=dict(filled=2, midpoint_gap=.30, modeled_cost=.20),
                     control=dict(filled=1, midpoint_gap=.10, modeled_cost=.10))
        parts = gap_attribution(.007, 100, costs)
        self.assertAlmostEqual(parts["midpoint"], .01)
        self.assertAlmostEqual(parts["execution"], -.002)
        self.assertAlmostEqual(parts["charges"], -.001)
        self.assertAlmostEqual(sum(parts.values()), .007)
        self.assertIsNone(gap_attribution(None, 100, costs))
        costs["strategy"]["midpoint_gap"] = None
        self.assertIsNone(gap_attribution(.007, 100, costs))
        costs["strategy"].update(filled=0, modeled_cost=0)
        self.assertAlmostEqual(gap_attribution(.007, 100, costs)["midpoint"], .005)


class CheckIntervals(unittest.TestCase):
    def test_bounded_recent_gaps_respect_process_start(self):
        from finance_ai.trial_monitor import stage_times
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"events"
            def write(offsets):
                path.write_text("\n".join(json.dumps(dict(runtime_stage="prospective_trial",
                    observed_at=(NOW+timedelta(seconds=t)).isoformat())) for t in offsets))
            now = NOW+timedelta(seconds=2000)
            write([-1000,0,600,600,670])
            result = stage_times(path,NOW,now)
            self.assertEqual(result["check_intervals"],2)
            self.assertEqual(result["longest_interval_seconds"],600)
            write([0] + list(range(600, 622)))
            result = stage_times(path,NOW,now)
            self.assertEqual(result["check_intervals"],20)
            self.assertEqual(result["longest_interval_seconds"],1)
            write([0,600,500])
            with self.assertRaises(ValueError):
                stage_times(path,NOW,now)
