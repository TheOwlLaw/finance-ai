import unittest
from unittest.mock import Mock

from finance_ai.providers.alpaca_data import AlpacaMarketData
from finance_ai.trial_distributions import estimate


def example():
    def fill(day, side, qty, symbol, leg):
        return dict(execution_session=day, filled_at=day+'T15:00:00Z', side=side,
                    symbol=symbol, filled_qty=qty, leg=leg)
    return dict(report=dict(comparison_status='measured', excess_return=0.01),
                marks=[dict(execution_session='2025-12-31')], plan=dict(initial_cash_each_leg=100),
                orders=[fill('2025-12-18','buy',2,'DBC','strategy'),
                        fill('2025-12-22','sell',2,'DBC','strategy'),
                        fill('2025-12-18','buy',.1,'SPY','control'),
                        fill('2025-12-19','buy',.01,'SPY','control')])


class Distributions(unittest.TestCase):
    def test_invalid_fills_suppress_estimate_before_fetch(self):
        market = Mock()
        for change in [dict(side='unknown'), dict(leg='other'), dict(filled_qty=-1),
                       dict(filled_qty='NaN'), dict(filled_qty='bad'), dict(filled_qty=3)]:
            with self.subTest(change=change):
                snapshot = example()
                snapshot['orders'][1].update(change)
                self.assertEqual(estimate(snapshot, market)['status'], 'review_holdings')
        snapshot = example()
        snapshot['orders'] = []
        self.assertEqual(estimate(snapshot, market)['status'], 'review_holdings')
        market.corporate_actions.assert_not_called()

    def test_unordered_fills_use_session_balances(self):
        market = Mock()
        market.corporate_actions.return_value = []
        snapshot = example()
        snapshot['orders'].reverse()
        self.assertEqual(estimate(snapshot, market)['status'], 'provisional')
        snapshot['orders'].append(dict(snapshot['orders'][0], symbol='DBC', filled_qty=1))
        snapshot['orders'][2]['filled_qty'] = 3
        self.assertEqual(estimate(snapshot, market)['status'], 'review_holdings')

    def test_pagination_and_ex_day_trades(self):
        market = AlpacaMarketData('mock','mock')
        def page(symbol, day, rate, token):
            row = dict(symbol=symbol, id=symbol, ex_date=day, rate=rate, special=False)
            return dict(corporate_actions=dict(cash_dividends=[row]), next_page_token=token)
        market._get = Mock(side_effect=[page('DBC','2025-12-22',.74424,'next'),
                                        page('SPY','2025-12-19',1.993368,None)])
        result = estimate(example(), market)
        self.assertAlmostEqual(result['estimated_excess'], .01+(1.48848-.1993368)/100)
        self.assertIn('end=2026-03-31',market._get.call_args.args[0])
        self.assertIn('page_token=next',market._get.call_args.args[0])

    def test_distinct_ids_cannot_double_credit_an_ex_date(self):
        market = Mock()
        action = dict(symbol="DBC",id="first",ex_date="2025-12-22",rate=.4,special=False)
        for rate in (.4,.45):
            market.corporate_actions.return_value = [
                ("cash_dividends",action),("cash_dividends",dict(action,id="second",rate=rate))]
            self.assertEqual(estimate(example(),market),{"status":"review_action_identity"})
        market.corporate_actions.return_value = [("cash_dividends",dict(action,id=""))]
        self.assertEqual(estimate(example(),market),{"status":"review_action_identity"})

    def test_separate_symbols_and_pre_entry_dividends(self):
        market = Mock()
        action = dict(symbol="DBC",id="first",ex_date="2025-12-22",rate=.4,special=False)
        market.corporate_actions.return_value = [
            ("cash_dividends",action),
            ("cash_dividends",dict(action,id="spy",symbol="SPY")),
            ("cash_dividends",dict(action,id="old",ex_date="2025-12-18")),
            ("cash_dividends",dict(action,id="old2",ex_date="2025-12-18"))]
        result = estimate(example(),market)
        self.assertAlmostEqual(result["estimated_excess"],.01+(.8-.044)/100)
        self.assertEqual(len(result["evidence"]),2)

    def test_unmeasured_and_unsupported(self):
        market = Mock()
        self.assertEqual(estimate({'report':{}},market)['status'],'not_measured')
        market.corporate_actions.assert_not_called()
        market.corporate_actions.return_value = [('forward_splits',dict(symbol='DBC',id='split'))]
        self.assertNotIn('estimated_excess',estimate(example(),market))

    def test_cached_actions_are_replayed_against_matching_fills(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        import json
        from finance_ai.trial_distributions import refresh, cache_path, cached_estimate
        snapshot = example()
        snapshot['report'].update(trial_id='test',plan_hash='abc',armed_at='2025-12-17')
        with TemporaryDirectory() as tmp, patch('finance_ai.trial_distributions.read_trial_snapshot',return_value=snapshot):
            trial = Mock()
            trial.database.path = Path(tmp)/'test.db'
            trial.history.corporate_actions.return_value = [
                ('cash_dividends',dict(id='a',symbol='DBC',ex_date='2025-12-22',rate=.5,special=False)),
                ('cash_dividends',dict(id='b',symbol='SPY',ex_date='2025-12-19',rate=2,special=False))]
            self.assertEqual(refresh(trial),'provisional')
            snapshot['report']['excess_return'] = -.02
            result = cached_estimate(trial.database.path,snapshot)
            self.assertAlmostEqual(result['spread'],-.012)
            self.assertEqual(len(result['evidence']),2)
            self.assertEqual(refresh(trial),'provisional')
            trial.history.corporate_actions.assert_called_once()
            snapshot['orders'][0]['filled_qty'] = 3
            self.assertIsNone(cached_estimate(trial.database.path,snapshot))
            snapshot['orders'][0]['filled_qty'] = 2
            path = cache_path(trial.database.path)
            payload = json.loads(path.read_text())
            payload['actions'][0][1]['rate'] = 200
            path.write_text(json.dumps(payload))
            self.assertIsNone(cached_estimate(trial.database.path,snapshot))


class CashComparisonTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = example()
        self.snapshot["plan"]["initial_cash_each_leg"] = 200
        self.snapshot["report"]["returns_after_modeled_costs"] = dict(strategy=.03, control=.02)
        self.cash = dict(status="provisional", strategy=1, control=4, spread=-.005)

    def test_cash_can_reverse_the_lead(self):
        from finance_ai.trial_distributions import return_comparison
        result = return_comparison(self.snapshot, self.cash)
        self.assertTrue(result["reversal"])
        self.assertAlmostEqual(result["rows"][0]["adjusted"], .035)
        self.assertAlmostEqual(result["rows"][1]["adjusted"], .04)
        self.assertAlmostEqual(result["gap"], -.005)

    def test_tie_and_unreconciled(self):
        from finance_ai.trial_distributions import return_comparison
        tie = dict(self.cash, control=3, spread=0)
        self.assertFalse(return_comparison(self.snapshot, tie)["reversal"])
        for update in (dict(status="review_required"),dict(control=-1),dict(spread=.5),
                       dict(strategy=float("nan"))):
            self.assertIsNone(return_comparison(self.snapshot, dict(self.cash, **update)))
