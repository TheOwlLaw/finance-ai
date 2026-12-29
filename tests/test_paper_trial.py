from copy import deepcopy
from datetime import datetime,timedelta,timezone
import json
from pathlib import Path
import tempfile
import unittest
import time
from zoneinfo import ZoneInfo
from unittest.mock import patch

from finance_ai.storage import Database
from finance_ai.execution import PaperExecutionService,PaperRiskLimits
from finance_ai.paper_trial import ProspectivePaperTrial,update_trial_order
from finance_ai.models import OrderIntent,IntentSide

UTC=timezone.utc
NOW=datetime(2026,12,14,14,36,tzinfo=UTC)


def plan():
    return json.loads((Path(__file__).resolve().parents[1]/'config'/'paper_trial_v1.json').read_text(encoding='utf-8'))


class Broker:
    BASE_URL='https://paper-api.alpaca.markets'
    def __init__(self):
        self.now=NOW; self.is_open=True; self.rows={}; self.timeout_after_submit=False
        self.partial=False; self.submit_calls=0; self.price=100
    def account(self): return {'id':'test-paper','status':'ACTIVE','currency':'USD','cash':'10000','equity':'10000','last_equity':'10000','buying_power':'10000'}
    def clock(self): return {'is_open':self.is_open,'timestamp':self.now.isoformat(),'next_open':(self.now+timedelta(days=1)).isoformat()}
    def calendar(self,start,end):
        days=[]; day=datetime.fromisoformat(start).date(); last=datetime.fromisoformat(end).date()
        while day<=last:
            if day.weekday()<5: days.append({'date':day.isoformat(),'open':'09:30','close':'16:00'})
            day+=timedelta(days=1)
        return days
    def asset(self,symbol): return {'tradable':True,'fractionable':True}
    def order_by_client_id(self,key): return deepcopy(self.rows.get(key))
    def positions(self):
        quantities={}
        for row in self.rows.values():
            quantities[row['symbol']]=quantities.get(row['symbol'],0)+float(row['filled_qty'])*(1 if row['side']=='buy' else -1)
        return [{'symbol':s,'qty':str(q),'market_value':str(q*self.price)} for s,q in quantities.items() if abs(q)>1e-8]
    def recent_orders(self): return list(self.rows.values())
    def open_orders(self): return [r for r in self.rows.values() if r['status']=='partially_filled']
    def cancel_order(self,key):
        for row in self.rows.values():
            if row['id']==key: row['status']='canceled'
    def submit(self,symbol,side,quantity,key):
        self.submit_calls+=1
        if key in self.rows: raise AssertionError('duplicate POST')
        qty=quantity/2 if self.partial else quantity
        row={'id':'broker-'+key,'client_order_id':key,'symbol':symbol,'side':side,
             'status':'partially_filled' if self.partial else 'filled','filled_qty':str(qty),
             'filled_avg_price':str(self.price),'filled_at':self.now.isoformat(),'submitted_at':self.now.isoformat()}
        self.rows[key]=row
        if self.timeout_after_submit:
            self.timeout_after_submit=False
            raise TimeoutError('response lost after broker accepted the order')
        return deepcopy(row)
    def submit_market_notional(self,symbol,side,notional,key): return self.submit(symbol,side,notional/self.price,key)
    def submit_market_quantity(self,symbol,side,quantity,key): return self.submit(symbol,side,float(quantity),key)


class Market:
    def __init__(self,broker): self.broker=broker; self.stale=False
    def latest_quote(self,symbol):
        stamp=self.broker.now-timedelta(minutes=1) if self.stale else self.broker.now
        return self.broker.price-.01,self.broker.price+.01,stamp
    def latest_trade(self,symbol): return self.broker.price,self.broker.now


class History:
    feed='sip'
    def __init__(self,broker): self.broker=broker; self.calls=0; self.favorite='DBC'; self.poison=False
    def daily_bars(self,symbol,start,end):
        self.calls+=1; calendar=self.broker.calendar(start,end[:10]); result=[]
        for index,row in enumerate(calendar):
            price=100+index*(2 if symbol==self.favorite else .1)
            result.append({'t':row['date']+'T05:00:00Z','o':price,'h':price,'l':price,'c':price})
        if self.poison:
            today=self.broker.now.date().isoformat()
            result.append({'t':today+'T05:00:00Z','o':1e8,'h':1e8,'l':1e8,'c':1e8})
        return result


class PaperTrialTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.db=Database(Path(self.temp.name)/'test.sqlite3'); self.db.initialize()
        self.broker=Broker(); self.market=Market(self.broker); self.history=History(self.broker)
        self.executor=PaperExecutionService(self.db,self.broker,self.market,PaperRiskLimits(200,1000,1000),armed=True)
        self.plan=plan(); self.trial=ProspectivePaperTrial(self.db,self.executor,self.history,self.plan)
    def test_batch_signal_matches_serial_and_cached_target_is_bound(self):
        self.history.poison = True
        reference = self.trial.preview(NOW, persist=False)
        def batch(symbols, start, end):
            return {s: self.history.daily_bars(s, start, end) for s in reversed(symbols)}
        with patch.object(self.history, 'daily_bars_batch', create=True, side_effect=batch) as fetch:
            self.assertEqual(self.trial.preview(NOW), reference)
            self.assertEqual(self.trial.preview(NOW), reference)
            fetch.assert_called_once()
        with self.db.connect() as db:
            db.execute("UPDATE paper_trial_signals SET target='QQQ'")
        with self.assertRaisesRegex(ValueError, 'evidence mismatch'):
            self.trial.preview(NOW)
        self.assertEqual(self.broker.submit_calls, 0)

    def test_daily_batch_pages_and_rejects_partial_or_unexpected_results(self):
        from finance_ai.providers.alpaca_data import AlpacaMarketData
        market = AlpacaMarketData('key', 'secret', 'sip')
        def fetch():
            return market.daily_bars_batch(['DBC','SPY'], 'start', 'end')
        first = dict(bars={'DBC':[1]}, next_page_token='next')
        with patch.object(market, '_get', side_effect=[first,dict(bars={'DBC':[2],'SPY':[3]})]) as request:
            self.assertEqual(fetch(), {'DBC':[1,2], 'SPY':[3]})
            for part in ('page_token=next', 'feed=sip', 'adjustment=all', 'timeframe=1Day'):
                self.assertIn(part, request.call_args.args[0])
        for pages in ([first,first], [dict(bars={'DBC':[1]})], [dict(bars={'OTHER':[1]})]):
            with patch.object(market, '_get', side_effect=pages), self.assertRaises(ValueError):
                fetch()

    def tearDown(self): self.temp.cleanup()
    def arm(self): return self.trial.arm(self.broker.now)
    def cycle(self): return self.trial.run_once(self.broker.now)

    def test_preview_uses_only_prior_sessions_and_reuses_frozen_evidence(self):
        self.history.poison=True
        preview=self.trial.preview(self.broker.now)
        self.assertEqual(preview['target'],'DBC')
        self.assertEqual(preview['signal_session'],'2026-12-11')
        self.assertEqual(self.broker.submit_calls,0)
        self.trial.preview(self.broker.now)
        self.assertEqual(self.history.calls,8)

    def test_closed_market_arms_without_orders_and_waits(self):
        self.broker.is_open=False; self.arm()
        self.assertEqual(self.cycle()['status'],'waiting_market_open')
        self.assertEqual(self.broker.submit_calls,0)

    def test_preflight_uses_next_session_without_persisting_a_signal_or_order(self):
        self.arm()
        self.broker.is_open = False
        close = NOW.replace(hour=22)
        next_open = (NOW + timedelta(days=1)).replace(minute=30)
        with self.db.connect() as connection:
            before = connection.execute('SELECT count(*) FROM paper_trial_signals').fetchone()[0]
        with patch.object(self.broker, 'clock', return_value={
                'is_open': False, 'timestamp': close.isoformat(), 'next_open': next_open.isoformat()}):
            result = self.trial.entry_preflight()
        self.assertEqual(result['status'], 'preflight_passed')
        self.assertEqual(result['signal_session'], NOW.date().isoformat())
        self.assertEqual(result['target'], 'DBC')
        self.assertEqual(self.broker.submit_calls, 0)
        self.assertEqual(self.trial.orders(), [])
        with self.db.connect() as connection:
            self.assertEqual(connection.execute('SELECT count(*) FROM paper_trial_signals').fetchone()[0], before)

    def test_preflight_identifies_hold_without_clearing_it(self):
        self.arm()
        clock = dict(is_open=False, timestamp=NOW.replace(hour=22).isoformat(),
                     next_open=(NOW+timedelta(days=1)).replace(minute=30).isoformat())
        with patch.object(self.broker, 'clock', return_value=clock):
            for reason, code in [('official provider health failure','provider_health'),
                                 ('private diagnostic','other_execution_hold')]:
                self.db.set_execution_frozen(True,reason)
                result = self.trial.entry_preflight()
                self.assertEqual(result['status'],'preflight_blocked')
                self.assertEqual(result['execution']['hold'],code)
                self.assertTrue(self.db.execution_frozen())
                self.assertNotIn('private diagnostic',str(result))
        self.assertEqual(self.broker.submit_calls,0)

    def test_preflight_rejects_daily_loss_and_nonfinite_power(self):
        self.arm()
        clock = dict(is_open=False, timestamp=NOW.replace(hour=22).isoformat(),
                     next_open=(NOW+timedelta(days=1)).replace(minute=30).isoformat())
        account = dict(self.broker.account(),buying_power='inf',currency='CAD',
                       equity=10000-self.trial.executor.limits.max_daily_loss)
        with patch.object(self.broker, 'clock', return_value=clock), patch.object(
                self.broker,'account',return_value=account):
            result = self.trial.entry_preflight()
        self.assertEqual(result['status'],'preflight_blocked')
        for key in ('buying_power_sufficient','within_daily_loss_limit','account_usd'):
            self.assertFalse(result['checks'][key])
        self.assertEqual(self.broker.submit_calls,0)

    def test_first_buy_requires_enough_power_for_both_legs(self):
        self.arm()
        account = dict(self.broker.account(), buying_power='150')
        with patch.object(self.broker, 'account', return_value=account):
            result = self.cycle()
        self.assertEqual(result['status'], 'risk_gate_blocked')
        self.assertEqual(self.broker.submit_calls, 0)
        account['buying_power'] = '199.80'
        with patch.object(self.broker, 'account', return_value=account):
            self.cycle()
        self.assertEqual(self.broker.submit_calls, 1)
        account['buying_power'] = '99.90'
        with patch.object(self.broker, 'account', return_value=account):
            self.cycle()
        self.assertEqual(self.broker.submit_calls, 2)

    def test_two_spy_legs_share_one_position_limit(self):
        self.history.favorite = 'SPY'
        self.arm()
        self.executor.limits = PaperRiskLimits(200, 150, 1000)
        self.assertEqual(self.cycle()['status'], 'risk_gate_blocked')
        self.assertEqual(self.broker.submit_calls, 0)

    def test_cash_signal_requires_only_control_power(self):
        with patch("finance_ai.paper_trial.choose_target", return_value=None), patch.object(
                self.broker, 'account', return_value=dict(self.broker.account(), buying_power='100')):
            self.arm()
            self.assertEqual(self.cycle()['status'], 'submitted')
        self.assertEqual(self.broker.submit_calls, 1)
        self.assertEqual(self.trial.orders()[0]['symbol'], 'SPY')

    def test_invalid_account_blocks_initial_and_pending_buys(self):
        self.arm()
        for field, value in (('last_equity', None), ('equity', 'NaN'), ('buying_power', 'inf'),
                             ('currency', 'CAD'), ('last_equity', True), ('equity', 'unknown')):
            account = self.broker.account()
            if value is None:
                del account[field]
            else:
                account[field] = value
            with patch.object(self.broker, 'account', return_value=account):
                result = self.cycle()
            self.assertEqual(result['status'], 'risk_gate_blocked', field)
            self.assertEqual(self.broker.submit_calls, 0)
        self.cycle()
        self.assertEqual(self.broker.submit_calls, 1)

    def test_unknown_position_value_blocks_buy(self):
        self.arm()
        positions = [dict(symbol=s, qty='0', market_value='nan') for s in ('DBC', 'SPY')]
        with patch.object(self.broker, 'positions', return_value=positions):
            result = self.cycle()
        self.assertEqual(result['status'], 'risk_gate_blocked')
        self.assertIn('position value', result['reason'])
        self.assertEqual(self.broker.submit_calls, 0)

    def test_invalid_buying_power_does_not_prevent_stop_sale(self):
        self.arm(); self.cycle(); self.cycle(); self.trial.request_stop()
        account = dict(self.broker.account(), buying_power='NaN', last_equity=None)
        with patch.object(self.broker, 'account', return_value=account):
            self.assertEqual(self.cycle()['status'], 'liquidating')

    def test_elapsed_window_and_grouped_quote_restrictions(self):
        from finance_ai.trial_ledger import read_trial_snapshot
        self.arm()
        self.market.stale=True
        for _ in range(2):
            self.assertEqual(self.cycle()['status'],'risk_gate_blocked')
            self.broker.now += timedelta(seconds=30)
        self.broker.now=NOW.replace(minute=46)
        self.assertEqual(self.cycle()['status'],'missed_window')
        self.broker.now+=timedelta(seconds=30)
        self.assertEqual(self.cycle()['status'],'entry_window_elapsed')
        rows=read_trial_snapshot(self.db,self.trial.trial_id)['blocks']
        self.assertEqual([r['status'] for r in rows],
                         ['entry_window_elapsed','missed_window','risk_gate_blocked'])
        self.assertIn('stale',rows[-1]['reason'])
        self.assertEqual(rows[-1]['cycles'],2)
        self.assertLess(rows[-1]['first_seen'],rows[-1]['last_seen'])
        self.assertEqual(self.broker.submit_calls,0)

    def test_entry_window_and_stale_quote_do_not_create_broker_orders(self):
        self.arm(); self.broker.now=NOW.replace(minute=31)
        self.assertEqual(self.cycle()['status'],'waiting_entry_window')
        self.broker.now=NOW; self.market.stale=True
        self.assertEqual(self.cycle()['status'],'risk_gate_blocked')
        self.assertEqual(self.broker.submit_calls,0)
        self.assertFalse(self.db.execution_frozen())

    def test_two_legs_have_distinct_orders_cash_and_modeled_costs(self):
        self.arm(); self.assertEqual(self.cycle()['status'],'submitted')
        self.assertEqual(self.broker.submit_calls,2)
        self.assertEqual(self.cycle()['status'],'rebalance_completed')
        self.assertEqual(self.cycle()['status'],'monitoring')
        self.assertEqual(self.broker.submit_calls,2)
        books=self.trial.books()
        self.assertEqual(set(books['strategy']['positions']),{'DBC'})
        self.assertEqual(set(books['control']['positions']),{'SPY'})
        self.assertAlmostEqual(books['strategy']['cash'],.0001)
        self.assertAlmostEqual(books['strategy']['modeled_cost'],.0999)
        report=self.trial.report()
        self.assertAlmostEqual(report['excess_return'],0)
        self.assertLess(report['returns_after_modeled_costs']['strategy'],0)

    def test_stale_control_quote_blocks_first_strategy_order_and_can_recover(self):
        self.arm()
        valid_quote = self.market.latest_quote
        def quote(symbol):
            bid, ask, observed = valid_quote(symbol)
            return bid, ask, observed - timedelta(minutes=1) if symbol == 'SPY' else observed
        with patch.object(self.market, 'latest_quote', side_effect=quote):
            blocked = self.cycle()
        self.assertEqual(blocked['status'], 'risk_gate_blocked')
        self.assertIn('SPY trial quote', blocked['reason'])
        self.assertEqual(self.broker.submit_calls, 0)
        self.assertEqual(self.cycle()['status'], 'order_recovered_or_submitted')
        self.cycle()
        self.assertEqual(self.broker.submit_calls, 2)

    def test_quote_retry_lost_ack_and_restart_preserve_one_buy_per_leg(self):
        self.arm()
        self.market.stale = True
        for _ in range(2):
            self.assertEqual(self.cycle()['status'], 'risk_gate_blocked')
            self.broker.now += timedelta(minutes=1)
        self.assertEqual(self.broker.submit_calls, 0)
        self.market.stale = False
        self.broker.timeout_after_submit = True
        with self.assertRaises(TimeoutError):
            self.cycle()
        self.assertEqual(self.broker.submit_calls, 1)
        self.executor = PaperExecutionService(self.db,self.broker,self.market,
                                              PaperRiskLimits(200,1000,1000),armed=True)
        self.trial = ProspectivePaperTrial(self.db,self.executor,self.history,self.plan)
        for _ in range(4):
            self.broker.now += timedelta(minutes=1)
            self.cycle()
        self.assertEqual(self.broker.submit_calls, 2)
        self.assertCountEqual([(r["symbol"],r["side"]) for r in self.broker.rows.values()],
                              [("DBC","buy"),("SPY","buy")])
        self.assertEqual(self.executor.reconcile()["status"], "ok")
        self.assertEqual(self.trial.report()["comparison_status"], "measured")

    def test_lost_ack_at_cutoff_defers_control_and_withholds_comparison(self):
        self.arm()
        self.broker.now = NOW.replace(minute=44,second=50)
        first = self.broker.now
        self.broker.timeout_after_submit = True
        with self.assertRaises(TimeoutError):
            self.cycle()
        for _ in range(2):
            self.broker.now += timedelta(minutes=1)
            self.assertEqual(self.cycle()["status"],"entry_window_elapsed")
            self.assertEqual(self.broker.submit_calls,1)
            report = self.trial.report()
            self.assertEqual(report["comparison_status"],"awaiting_matched_entry")
            self.assertIsNone(report["excess_return"])
        self.broker.now = NOW+timedelta(days=1)
        self.assertEqual(self.cycle()["status"],"submitted")
        self.assertEqual(self.cycle()["status"],"rebalance_completed")
        self.assertEqual(self.broker.submit_calls,2)
        self.assertEqual([r["symbol"] for r in self.broker.rows.values()],["DBC","SPY"])
        self.assertEqual(self.trial.report()["first_fill_skew_seconds"],
                         (self.broker.now-first).total_seconds())

    def test_missing_lookup_after_accepted_post_does_not_resubmit(self):
        self.arm()
        self.broker.timeout_after_submit=True
        with self.assertRaises(TimeoutError):
            self.cycle()
        with patch.object(self.broker, 'order_by_client_id', return_value=None):
            for _ in range(2):
                self.assertEqual(self.cycle()['status'], 'unresolved_order_waiting')
                self.assertEqual(self.broker.submit_calls, 1)
        self.cycle()
        self.assertEqual(self.broker.submit_calls, 2)
        self.assertEqual(self.cycle()['status'], 'rebalance_completed')

    def test_freeze_during_last_reservation_prevents_submission(self):
        self.arm()
        reserve = self.trial._reserve
        def freeze(symbols, now):
            reserve(symbols, now)
            if len(symbols)==1:
                self.db.set_execution_frozen(True, 'manual hold')
        with patch.object(self.trial, '_reserve', side_effect=freeze):
            self.assertEqual(self.cycle()['status'], 'risk_gate_blocked')
        self.assertEqual(self.broker.submit_calls, 0)

    def test_recovered_plan_requires_original_target(self):
        self.arm()
        self.market.stale=True
        self.assertEqual(self.cycle()['status'], 'risk_gate_blocked')
        self.market.stale=False
        with self.db.connect() as db:
            db.execute("UPDATE paper_trial_decisions SET target='QQQ'")
        with self.assertRaisesRegex(ValueError, 'signal evidence'):
            self.cycle()
        self.assertEqual(self.broker.submit_calls, 0)

    def test_lost_post_response_is_recovered_without_duplicate_order(self):
        self.arm(); self.broker.timeout_after_submit=True
        with self.assertRaises(TimeoutError): self.cycle()
        self.cycle(); self.cycle()
        self.assertEqual(self.broker.submit_calls,2)
        self.assertEqual(len(self.broker.rows),2)
        self.assertEqual(self.executor.reconcile()['status'],'ok')

    def test_canceled_half_buy_warns_before_next_valuation(self):
        from finance_ai.trial_pending import partial_buy_warnings
        from finance_ai.trial_ledger import read_trial_snapshot
        submit = self.broker.submit

        def asymmetric(symbol, *args):
            self.broker.partial = symbol == "DBC"
            return submit(symbol, *args)

        self.broker.submit = asymmetric
        self.arm()
        self.cycle()
        self.assertEqual(self.cycle()["status"], "waiting_order_fills")
        snap = read_trial_snapshot(self.db, self.trial.trial_id)
        self.assertIsNone(snap["report"]["excess_return"])
        self.assertEqual(list(partial_buy_warnings(snap)), [])
        for row in self.broker.rows.values():
            if row["symbol"] == "DBC":
                self.broker.cancel_order(row["id"])
        self.executor.reconcile()
        snap = read_trial_snapshot(self.db, self.trial.trial_id)
        warning, = partial_buy_warnings(snap)
        self.assertIn("0.4995 DBC", warning)
        self.assertIn("USD 50.00", warning)
        self.assertIsNone(snap["report"]["excess_return"])
        self.cycle()
        self.cycle()
        self.assertEqual(self.broker.submit_calls, 2)

    def test_shared_reconciliation_accounts_for_canceled_partial_fill(self):
        self.arm(); self.broker.partial=True
        self.cycle()
        self.assertEqual(self.executor.reconcile()['status'],'ok')
        for row in self.broker.rows.values(): row['status']='canceled'
        self.assertEqual(self.executor.reconcile()['status'],'ok')
        self.assertGreater(self.trial.books()['strategy']['positions']['DBC'],0)

    def test_regressed_cumulative_fill_is_rejected(self):
        self.arm(); self.cycle()
        row=next(iter(self.broker.rows.values())).copy(); row['filled_qty']='0'
        with self.db.connect() as c:
            with self.assertRaisesRegex(ValueError,'regressed'):
                update_trial_order(c,row,self.broker.now)

    def test_rebalance_sells_owned_quantity_then_buys_new_target(self):
        self.arm(); self.cycle(); self.cycle()
        first_control=self.trial.books()['control']['positions'].copy()
        calendar=self.broker.calendar('2026-12-14','2027-02-20')
        target=calendar[21]['date']
        self.broker.now=datetime.fromisoformat(target+'T14:36:00+00:00')
        self.history.favorite='GLD'
        self.assertEqual(self.cycle()['status'],'rebalance_selling')
        self.assertEqual(self.cycle()['status'],'submitted')
        self.assertEqual(self.cycle()['status'],'rebalance_completed')
        self.assertEqual(set(self.trial.books()['strategy']['positions']),{'GLD'})
        self.assertEqual(self.trial.books()['control']['positions'],first_control)
        self.assertEqual(self.executor.reconcile()['status'],'ok')

    def block_control_after_first_fill(self):
        self.arm()
        original = self.market.latest_quote
        def quote(symbol):
            if symbol=='SPY' and self.broker.rows:
                return 99.99,100.01,self.broker.now-timedelta(minutes=1)
            return original(symbol)
        with patch.object(self.market,'latest_quote',side_effect=quote):
            self.assertEqual(self.cycle()['status'],'risk_gate_blocked')
        self.assertEqual(self.broker.submit_calls,1)
        self.assertIsNone(self.trial.report()['excess_return'])

    def test_stop_retires_only_unclaimed_control_and_sells_strategy(self):
        self.block_control_after_first_fill()
        self.trial.request_stop()
        self.assertEqual(self.cycle()['status'],'liquidating')
        self.assertEqual(self.cycle()['status'],'stopped')
        self.assertEqual(self.broker.positions(),[])
        self.assertEqual(self.broker.submit_calls,2)
        self.assertEqual([o['status'] for o in self.trial.orders() if o['leg']=='control'],['local_expired'])

    def test_loss_stop_precedes_retry_of_control(self):
        self.block_control_after_first_fill()
        self.broker.price=70
        self.assertEqual(self.cycle()['status'],'liquidating')
        self.assertEqual(self.cycle()['status'],'stopped')
        self.assertEqual(self.trial.report()['stop_reason'],'loss_stop')
        self.assertFalse(any(o['symbol']=='SPY' for o in self.broker.rows.values()))

    def test_stop_does_not_discard_unknown_control(self):
        self.block_control_after_first_fill()
        with self.db.connect() as c:
            c.execute("UPDATE paper_trial_orders SET status='unknown' WHERE leg='control'")
        self.trial.request_stop()
        self.assertEqual(self.cycle()['status'],'unresolved_order_waiting')
        self.assertEqual(self.broker.submit_calls,1)

    def test_timeout_before_control_does_not_rewind_completed_session(self):
        self.arm()
        self.broker.timeout_after_submit=True
        with self.assertRaises(TimeoutError):
            self.cycle()
        self.broker.now=NOW+timedelta(days=1)
        self.assertEqual(self.cycle()['status'],'submitted')
        self.assertEqual(self.cycle()['status'],'rebalance_completed')
        self.broker.now+=timedelta(minutes=1)
        self.assertEqual(self.cycle()['status'],'monitoring')
        report=self.trial.report()
        self.assertEqual(report['last_rebalance_session'],'2026-12-15')
        self.assertEqual(report['comparison_status'],'measured')
        self.assertEqual(self.broker.submit_calls,2)
        with self.db.connect() as c:
            rows=c.execute('SELECT status FROM paper_trial_decisions ORDER BY execution_session')
            self.assertEqual([r[0] for r in rows],['superseded','completed'])

    def test_entry_exposure_until_control_catches_up(self):
        from finance_ai.trial_ledger import read_trial_snapshot,unmatched_entry
        self.block_control_after_first_fill()
        def snapshot():
            return read_trial_snapshot(self.db,self.trial.trial_id)
        self.broker.now=NOW.replace(minute=46)
        self.cycle()
        snap = snapshot()
        exposure = unmatched_entry(snap)
        self.assertEqual(exposure["leg"],"strategy")
        self.assertEqual(exposure["other"],"control")
        self.assertTrue(exposure["positions"])
        self.assertIsNone(snap["report"]["excess_return"])
        self.broker.now=NOW+timedelta(days=1)
        self.cycle()
        self.cycle()
        self.assertIsNone(unmatched_entry(snapshot()))
        self.assertEqual(self.broker.submit_calls,2)

    def test_intended_cash_is_not_a_missing_leg(self):
        from finance_ai.trial_ledger import unmatched_entry
        snap = dict(report=dict(comparison_status="awaiting_matched_entry",last_rebalance_session=None,
                    books=dict(strategy=dict(positions={}),control=dict(positions={"SPY":1},cash=0))),
                    decision=dict(target=None),orders=[])
        self.assertIsNone(unmatched_entry(snap))
        snap["decision"]["target"]="DBC"
        self.assertIsNone(unmatched_entry(snap)["order_status"])
        snap["orders"].append(dict(side="buy",leg="strategy",status="submitted"))
        self.assertEqual(unmatched_entry(snap)["order_status"],"submitted")

    def test_delayed_control_fill_shows_skew_without_rebuying_strategy(self):
        self.block_control_after_first_fill()
        self.broker.now=NOW.replace(minute=46)
        self.assertEqual(self.cycle()['status'],'missed_window')
        self.broker.now=NOW+timedelta(days=1)
        self.assertEqual(self.cycle()['status'],'submitted')
        self.assertIsNone(self.trial.report()['excess_return'])
        self.assertEqual(self.cycle()['status'],'rebalance_completed')
        self.assertEqual(self.trial.report()['first_fill_skew_seconds'],86400)
        self.assertEqual(self.broker.submit_calls,2)

    def canceled_partial_exit(self,days=1):
        self.arm()
        self.cycle()
        self.cycle()
        self.broker.now += timedelta(days=days)
        self.trial.request_stop()
        self.broker.partial = True
        self.assertEqual(self.cycle()['status'],'liquidating')
        sale, = [r for r in self.broker.rows.values() if r['side']=='sell']
        self.assertEqual(self.cycle()['status'],'waiting_order_fills')
        self.broker.cancel_order(sale['id'])
        self.broker.partial = False
        return sale

    def test_stop_sells_only_remaining_shares_after_partial_cancel(self):
        sale = self.canceled_partial_exit()
        self.assertEqual(self.cycle()['status'],'liquidating')
        self.assertEqual(self.cycle()['status'],'liquidating')
        self.assertEqual(self.cycle()['status'],'stopped')
        sales = [r for r in self.broker.rows.values() if r['side']=='sell' and r['symbol']==sale['symbol']]
        self.assertEqual(len(sales),2)
        self.assertNotEqual(sales[0]['client_order_id'],sales[1]['client_order_id'])
        self.assertAlmostEqual(float(sales[0]['filled_qty']),float(sales[1]['filled_qty']),places=8)
        self.assertEqual(self.broker.positions(),[])

    def test_remainder_rechecks_cancellation_on_every_retry(self):
        sale = self.canceled_partial_exit()
        with patch.object(self.broker,'open_orders',return_value=[sale]):
            self.assertEqual(self.cycle()['status'],'risk_gate_blocked')
        sale['status']='partially_filled'
        self.assertEqual(self.cycle()['status'],'risk_gate_blocked')
        self.assertEqual(self.broker.submit_calls,3)
        sale['status']='canceled'
        self.assertEqual(self.cycle()['status'],'order_recovered_or_submitted')
        self.assertEqual(self.broker.submit_calls,4)

    def test_same_day_stop_respects_cap_and_resumes_next_session(self):
        self.canceled_partial_exit(days=0)
        result = self.cycle()
        self.assertEqual((result['status'],result['leg']),('liquidating','control'))
        self.assertEqual(self.cycle()['status'],'risk_gate_blocked')
        self.assertEqual(self.broker.submit_calls,4)
        self.broker.now += timedelta(days=1)
        self.assertEqual(self.cycle()['status'],'liquidating')
        self.assertEqual(self.cycle()['status'],'stopped')
        self.assertEqual(self.broker.positions(),[])

    def expire_rebalance_sale(self):
        self.arm()
        self.cycle()
        self.cycle()
        session = self.broker.calendar('2026-12-14','2027-02-20')[21]['date']
        self.broker.now = datetime.fromisoformat(session+'T14:36:00+00:00')
        self.history.favorite = 'GLD'
        with patch.object(self.broker,'asset',return_value={'tradable':False}):
            self.assertEqual(self.cycle()['status'],'risk_gate_blocked')
        self.broker.now += timedelta(hours=1)
        self.assertEqual(self.cycle()['status'],'missed_window')
        self.assertEqual(self.cycle()['status'],'entry_window_elapsed')
        sale, = [row for row in self.trial.orders() if row['side']=='sell']
        self.assertEqual(sale['status'],'local_expired')
        self.assertEqual(self.broker.submit_calls,2)
        return sale['client_order_id']

    def test_stop_after_expired_rebalance_sale(self):
        key = self.expire_rebalance_sale()
        self.trial.request_stop()
        self.assertEqual(self.cycle()['status'],'liquidating')
        self.assertIn(key,self.broker.rows)
        self.assertEqual(self.cycle()['status'],'liquidating')
        self.assertEqual(self.cycle()['status'],'stopped')
        self.assertEqual(self.broker.submit_calls,4)
        self.assertEqual(self.broker.positions(),[])

    def test_stop_cannot_reclaim_expired_sale_with_prior_quote(self):
        key = self.expire_rebalance_sale()
        self.trial.request_stop()
        now = self.broker.now.isoformat()
        with self.db.connect() as c:
            c.execute('INSERT INTO paper_trial_quotes VALUES (?,99,100,?,?,?)',(key,now,now,'iex'))
        self.assertEqual(self.cycle()['status'],'risk_gate_blocked')
        self.assertNotIn(key,self.broker.rows)
        self.assertEqual(self.broker.submit_calls,2)

    def test_stop_retries_same_session_exit_after_entry_cutoff(self):
        self.arm()
        self.cycle()
        self.cycle()
        self.broker.now += timedelta(hours=2)
        self.trial.request_stop()
        with patch.object(self.broker,'asset',return_value={'tradable':False}):
            self.assertEqual(self.cycle()['status'],'risk_gate_blocked')
        planned, = [r for r in self.trial.orders() if r['side']=='sell']
        self.assertEqual(planned['status'],'planned')
        self.assertEqual(self.broker.submit_calls,2)
        self.broker.is_open=False
        self.assertEqual(self.cycle()['status'],'waiting_market_open')
        self.broker.is_open=True
        self.assertEqual(self.cycle()['status'],'order_recovered_or_submitted')
        self.assertIn(planned['client_order_id'],self.broker.rows)
        self.assertEqual(self.cycle()['status'],'liquidating')
        self.assertEqual(self.cycle()['status'],'stopped')
        self.assertEqual(self.broker.submit_calls,4)
        self.assertEqual(self.broker.positions(),[])

    def test_prior_day_stop_exit_expires_without_rewriting_completed_entry(self):
        self.arm()
        self.cycle()
        self.assertEqual(self.cycle()['status'],'rebalance_completed')
        self.trial.request_stop()
        with patch.object(self.broker,'asset',return_value={'tradable':False}):
            self.assertEqual(self.cycle()['status'],'risk_gate_blocked')
        self.broker.now += timedelta(days=1)
        self.assertEqual(self.cycle()['status'],'missed_window')
        self.assertEqual(self.broker.submit_calls,2)
        with self.db.connect() as db:
            status = db.execute('SELECT status FROM paper_trial_decisions').fetchone()[0]
        self.assertEqual(status,'completed')
        self.assertEqual(self.cycle()['status'],'liquidating')

    def test_stop_claim_crosses_early_close(self):
        self.arm(); self.cycle(); self.cycle(); self.trial.request_stop()
        self.broker.now = NOW.replace(hour=17, minute=59, second=59)
        clock = [self.broker.now]
        calendar = self.broker.calendar
        claim = self.trial._claim_submission
        submitted = self.broker.submit_calls

        def short_day(start, end):
            rows = calendar(start, end)
            rows[-1]["close"] = "13:00"
            return rows

        def pause(*args):
            result = claim(*args)
            clock[0] += timedelta(seconds=1)
            return result

        with patch.object(self.broker, "calendar", side_effect=short_day), patch.object(
                self.trial, "_claim_submission", side_effect=pause), patch.object(
                self.trial, "_clock_time", side_effect=lambda _: clock[0]):
            result = self.cycle()
        self.assertEqual(result["status"], "risk_gate_blocked")
        self.assertIn("session", result["reason"])
        self.assertEqual(self.broker.submit_calls, submitted)
        self.assertEqual(self.trial.state()["status"], "stopping")
        self.broker.now = NOW + timedelta(days=1)
        self.assertEqual(self.cycle()["status"], "missed_window")
        self.assertEqual(self.cycle()["status"], "liquidating")
        self.assertEqual(self.broker.submit_calls, submitted+1)

    def test_stop_liquidates_both_legs_and_does_not_restart(self):
        self.arm(); self.cycle(); self.cycle(); self.trial.request_stop()
        self.assertEqual(self.cycle()['status'],'liquidating')
        self.assertEqual(self.cycle()['status'],'liquidating')
        self.assertEqual(self.cycle()['status'],'stopped')
        self.assertFalse(self.trial.books()['strategy']['positions'])
        self.assertFalse(self.trial.books()['control']['positions'])
        with self.assertRaises(ValueError): self.arm()
        self.assertEqual(self.executor.reconcile()['status'],'ok')

    def test_changed_plan_and_nonpaper_broker_are_rejected(self):
        self.arm(); changed=deepcopy(self.plan); changed['cost_bps_each_fill']=11
        modified=ProspectivePaperTrial(self.db,self.executor,self.history,changed)
        with self.assertRaisesRegex(ValueError,'plan changed'): modified.state()
        self.broker.BASE_URL='https://example.invalid'
        with self.assertRaises(ValueError): ProspectivePaperTrial(self.db,self.executor,self.history,self.plan)

    def test_execution_freeze_and_active_lease_block_new_orders(self):
        self.arm(); self.db.set_execution_frozen(True,'test')
        self.assertEqual(self.cycle()['status'],'global_execution_blocked')
        self.db.set_execution_frozen(False)
        with self.db.connect() as c:
            c.execute('INSERT INTO paper_trial_leases VALUES (?,?,?)',(self.trial.trial_id,'other',(NOW+timedelta(hours=1)).isoformat()))
        self.assertEqual(self.cycle()['status'],'another_cycle_running')
        self.assertEqual(self.broker.submit_calls,0)

    def _simulate_stale_expiry(self, mutation, expected):
        self.arm()
        self.market.stale = True
        self.assertEqual(self.cycle()['status'], 'risk_gate_blocked')
        self.market.stale = False
        self.broker.now = NOW.replace(hour=15,minute=0)
        expire = self.trial._expire_local

        def race(row, current):
            with self.db.connect() as c:
                self.assertEqual(c.execute(mutation).rowcount, 1)
            expire(row, current)

        with patch.object(self.trial,'_expire_local',side_effect=race):
            result = self.cycle()
        self.assertEqual(result['status'],'risk_gate_blocked')
        self.assertIn('cannot expire',result['reason'])
        self.assertEqual(self.trial.orders()[0]['status'],expected)
        self.assertEqual(self.broker.submit_calls,0)
        with self.db.connect() as c:
            self.assertEqual(c.execute('SELECT status FROM paper_trial_decisions').fetchone()[0],'planned')

    def test_expiry_preserves_claimed_order(self):
        self._simulate_stale_expiry("UPDATE paper_trial_orders SET status='submitting'",'submitting')

    def test_expiry_lost_lease(self):
        self._simulate_stale_expiry("UPDATE paper_trial_leases SET owner='replacement'",'planned')

    def test_known_unsubmitted_order_expires_after_window_instead_of_hanging(self):
        self.arm(); self.market.stale=True
        self.assertEqual(self.cycle()['status'],'risk_gate_blocked')
        self.market.stale=False; self.broker.now=NOW.replace(hour=15,minute=0)
        self.assertEqual(self.cycle()['status'],'missed_window')
        self.assertEqual(self.broker.submit_calls,0)
        self.broker.now=NOW+timedelta(days=1)
        self.assertEqual(self.cycle()['status'],'submitted')

    def test_stop_cancels_pending_buys_before_liquidating_partial_quantities(self):
        self.arm(); self.broker.partial=True; self.cycle(); self.trial.request_stop()
        self.assertEqual(self.cycle()['status'],'cancel_requested')
        self.assertEqual(self.cycle()['status'],'cancel_requested')
        self.broker.partial=False
        self.assertEqual(self.cycle()['status'],'liquidating')
        self.assertEqual(self.cycle()['status'],'liquidating')
        self.assertEqual(self.cycle()['status'],'stopped')

    def test_account_position_conflict_prevents_trial_admission(self):
        self.broker.positions=lambda:[{'symbol':'SPY','qty':'1','market_value':'100'}]
        with self.assertRaisesRegex(ValueError,'non-trial position'): self.arm()
        self.assertIsNone(self.trial.state())

    def test_reservation_blocks_event_strategy_entry(self):
        self.arm()
        intent=OrderIntent('unsubmitted-event',1,'SPY',IntentSide.BUY,25,NOW,NOW+timedelta(hours=1))
        with patch('finance_ai.execution.utc_now',return_value=NOW):
            allowed,reasons,_=self.executor.risk_check(intent)
        self.assertFalse(allowed)
        self.assertIn('symbol is reserved by a prospective paper trial',reasons)

    def test_completed_session_horizon_closes_trial(self):
        self.arm(); self.cycle(); self.cycle()
        days=self.broker.calendar('2026-12-14','2027-05-01')
        self.broker.now=datetime.fromisoformat(days[63]['date']+'T09:36:00').replace(tzinfo=ZoneInfo('America/New_York')).astimezone(UTC)
        self.assertEqual(self.cycle()['status'],'liquidating')
        self.assertEqual(self.cycle()['status'],'liquidating')
        self.assertEqual(self.cycle()['status'],'completed')
        self.assertEqual(self.trial.report()['stop_reason'],'evaluation_horizon_reached')

    def test_pause_after_claim_does_not_submit_stale_order(self):
        self.arm()
        clock = [NOW]
        claim = self.trial._claim_submission

        def pause(*args):
            result = claim(*args)
            clock[0] += timedelta(seconds=16)
            return result

        with patch.object(self.trial, '_claim_submission', side_effect=pause), patch.object(
                self.trial, '_clock_time', side_effect=lambda _: clock[0]):
            result = self.cycle()
        self.assertEqual(result['status'], 'risk_gate_blocked')
        self.assertIn('expired', result['reason'])
        self.assertEqual(self.broker.submit_calls, 0)
        self.assertEqual(self.trial.orders()[0]['status'], 'planned')
        with self.db.connect() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM paper_trial_quotes').fetchone()[0], 0)
        self.cycle()
        self.assertEqual(self.broker.submit_calls, 1)

    def test_changed_claim_preserves_broker_evidence_after_pause(self):
        self.arm()
        clock = [NOW]
        claim = self.trial._claim_submission

        def pause(*args):
            result = claim(*args)
            with self.db.connect() as c:
                c.execute("UPDATE paper_trial_orders SET broker_order_id='observed' WHERE status='submitting'")
            clock[0] += timedelta(seconds=16)
            return result

        with patch.object(self.trial, '_claim_submission', side_effect=pause), patch.object(
                self.trial, '_clock_time', side_effect=lambda _: clock[0]):
            result = self.cycle()
        self.assertEqual(result['status'], 'risk_gate_blocked')
        self.assertIn('changed trial claim', result['reason'])
        self.assertEqual(self.broker.submit_calls, 0)
        self.assertEqual(self.trial.orders()[0]['broker_order_id'], 'observed')
        with self.db.connect() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM paper_trial_quotes').fetchone()[0], 1)

    def test_stale_second_clock_leaves_order_unclaimed(self):
        self.arm()
        fresh = self.broker.clock()
        stale = dict(fresh, timestamp=(NOW-timedelta(seconds=31)).isoformat())
        with patch.object(self.broker, 'clock', side_effect=[fresh, stale]):
            result = self.cycle()
        self.assertEqual(result['status'], 'risk_gate_blocked')
        self.assertIn('stale', result['reason'])
        self.assertEqual(self.broker.submit_calls, 0)
        self.assertEqual(self.trial.orders()[0]['status'], 'planned')
        self.cycle()
        self.cycle()
        self.assertEqual(self.broker.submit_calls, 2)

    def test_resume_during_quote_requires_new_cycle(self):
        self.arm()
        now = [NOW]
        def suspended(symbol):
            now[0] += timedelta(minutes=12)
            return 99.99, 100.01, NOW
        with patch('finance_ai.paper_trial.utc_now', side_effect=lambda: now[0]), patch.object(
                self.market, 'latest_quote', side_effect=suspended):
            result = self.trial.run_once()
        self.assertEqual(result['status'], 'risk_gate_blocked')
        self.assertIn('discontinuity', result['reason'])
        self.assertEqual(self.broker.submit_calls, 0)

    def test_counterpart_expires_during_strategy_quote(self):
        self.arm()
        clock = [NOW]
        def delayed(symbol):
            if symbol == 'DBC':
                clock[0] = NOW + timedelta(seconds=16)
            return 99.99, 100.01, clock[0]
        with patch.object(self.trial, '_clock_time', side_effect=lambda _: clock[0]), patch.object(
                self.market, 'latest_quote', side_effect=delayed):
            result = self.cycle()
        self.assertEqual(result['status'], 'risk_gate_blocked')
        self.assertIn('expired', result['reason'])
        self.assertEqual(self.broker.submit_calls, 0)
        self.assertEqual(self.trial.orders()[0]['status'], 'planned')

    def test_mark_uses_completion_time_and_rejects_expired_first_leg(self):
        self.arm()
        self.cycle()
        with patch.object(self.trial, '_clock_time', return_value=NOW+timedelta(seconds=4)):
            self.trial._mark(NOW, '2026-12-14')
        with self.db.connect() as db:
            latest = db.execute('SELECT observed_at FROM paper_trial_marks ORDER BY id DESC').fetchone()
        self.assertEqual(latest[0], (NOW+timedelta(seconds=4)).isoformat(timespec='microseconds'))
        from finance_ai.paper_trial import TrialGateError
        with patch.object(self.trial, '_clock_time', side_effect=[NOW,NOW,NOW+timedelta(seconds=16)]):
            with self.assertRaisesRegex(TrialGateError,'expired'):
                self.trial._mark(NOW,'2026-12-14')

    def test_explicit_clock_is_stable_when_broker_response_latencies_differ(self):
        original=self.broker.clock
        calls=[]
        def slow_first_clock():
            calls.append(1)
            if len(calls)==1: time.sleep(.03)
            return original()
        self.broker.clock=slow_first_clock
        self.arm(); self.cycle(); self.cycle()
        with self.db.connect() as c:
            marks=c.execute('SELECT observed_at FROM paper_trial_marks ORDER BY id').fetchall()
        self.assertEqual({row[0] for row in marks},{NOW.isoformat(timespec='microseconds')})
        self.assertLess(self.trial.report()['returns_after_modeled_costs']['strategy'],0)


if __name__=='__main__': unittest.main()
