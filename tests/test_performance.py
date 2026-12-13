from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
from unittest.mock import patch

from finance_ai.performance import daily_account_comparison, PaperPerformanceTracker
from finance_ai.providers.alpaca_data import AlpacaMarketData
from finance_ai.providers.alpaca_paper import AlpacaPaperBroker
from finance_ai.storage import Database
from finance_ai.runtime import ContinuousRuntime
import io
import json
from contextlib import redirect_stdout

UTC = timezone.utc
AS_OF = datetime(2026, 12, 12, 20, tzinfo=UTC)


def history():
    return {'timestamp': [int(datetime(2026, 12, day, 21, tzinfo=UTC).timestamp()) for day in (10, 11)],
            'equity': [10000, 10100]}


def bars():
    return [{'t': f'2026-12-{day}T05:00:00Z', 'c': close} for day, close in ((10, 100), (11, 102))]


class PerformanceTests(unittest.TestCase):
    def test_serve_emits_one_cycle_result_before_waiting(self):
        runtime=ContinuousRuntime(Mock())
        runtime.run_once=Mock(return_value={'paper':{'status':'ok','entries':0}})
        output=io.StringIO()
        with redirect_stdout(output), patch('finance_ai.runtime.time.sleep',side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                runtime.serve(60)
        self.assertEqual(json.loads(output.getvalue()),{'paper':{'status':'ok','entries':0}})

    def test_idle_cash_and_full_account_equity_are_compared(self):
        result = daily_account_comparison(history(), bars(), [], AS_OF)
        self.assertEqual(result['status'], 'measured')
        self.assertAlmostEqual(result['account_return'], .01)
        self.assertAlmostEqual(result['benchmark_return'], .02)
        self.assertAlmostEqual(result['excess_return'], -.01)

    def test_transfers_and_unknown_activities_prevent_profit_claim(self):
        for activity in ('CSD', 'CSW', 'UNKNOWN', 'DIV'):
            result = daily_account_comparison(history(), bars(), [{'activity_type': activity}], AS_OF)
            self.assertEqual(result['status'], 'cashflow_review_required')
            self.assertIsNone(result['account_return'])

    def test_fills_are_not_external_cashflows(self):
        self.assertEqual(daily_account_comparison(history(), bars(), [{'activity_type': 'FILL'}], AS_OF)['status'], 'measured')

    def test_missing_benchmark_is_not_forward_filled(self):
        result = daily_account_comparison(history(), bars()[:1], [], AS_OF)
        self.assertEqual(result['missing_benchmark_dates'], ['2026-12-11'])
        self.assertIsNone(result['excess_return'])

    def test_current_day_is_excluded(self):
        result = daily_account_comparison(history(), bars(), [], datetime(2026, 12, 11, 22, tzinfo=UTC))
        self.assertEqual(result['sessions'], 1)
        self.assertEqual(result['status'], 'insufficient_data')

    def test_invalid_history_fails(self):
        for bad in ({'timestamp': [1], 'equity': []},
                    {'timestamp': history()['timestamp'], 'equity': [100, float('nan')]},
                    {'timestamp': history()['timestamp'] * 2, 'equity': [100] * 4}):
            with self.assertRaises(ValueError):
                daily_account_comparison(bad, bars(), [], AS_OF)

    def test_drawdown_is_from_running_peak(self):
        h = history()
        h['equity'] = [100, 90]
        result = daily_account_comparison(h, bars(), [], AS_OF)
        self.assertAlmostEqual(result['account_max_drawdown'], -.1)

    def test_account_gap_is_not_silently_dropped(self):
        h = history()
        h['timestamp'][0] = int(datetime(2026, 12, 9, 21, tzinfo=UTC).timestamp())
        b = [{'t': '2026-12-09T05:00:00Z', 'c': 99}] + bars()
        result = daily_account_comparison(h, b, [], AS_OF)
        self.assertEqual(result['status'], 'missing_account_data')
        self.assertEqual(result['missing_account_dates'], ['2026-12-10'])

    def test_pagination_repetition_is_rejected(self):
        broker = AlpacaPaperBroker('fake', 'fake')
        broker._request = Mock(return_value=[{'id': str(i)} for i in range(100)])
        with self.assertRaises(ValueError):
            broker.account_activities('2026-12-10', '2026-12-12')
        market = AlpacaMarketData('fake', 'fake')
        market._get = Mock(return_value={'bars': [], 'next_page_token': 'same'})
        with self.assertRaises(ValueError):
            market.daily_bars('SPY', '2026-12-10', '2026-12-12')

    def test_snapshot_is_persistent_account_scoped_and_cached(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Database(Path(directory) / 'test.sqlite3')
            database.initialize()
            broker, market = Mock(), Mock()
            broker.BASE_URL = 'https://paper-api.alpaca.markets'
            broker.account.return_value = {'id': 'paper-account-1'}
            broker.portfolio_history.return_value = history()
            broker.account_activities.return_value = []
            market.feed = 'iex'
            market.daily_bars.return_value = bars()
            tracker = PaperPerformanceTracker(database, broker, market)
            first = tracker.refresh(AS_OF)
            cached = tracker.refresh(AS_OF, max_age_seconds=3600)
            self.assertTrue(cached['cached'])
            self.assertEqual(first['manifest_hash'], cached['manifest_hash'])
            broker.portfolio_history.assert_called_once()
            broker.account.return_value = {'id': 'different-paper-account'}
            tracker.refresh(AS_OF, max_age_seconds=3600)
            self.assertEqual(broker.portfolio_history.call_count, 2)
            with database.connect() as connection:
                self.assertEqual(connection.execute('SELECT COUNT(DISTINCT account_hash) FROM paper_performance_runs').fetchone()[0], 2)

    def test_provider_pagination(self):
        broker = AlpacaPaperBroker('fake', 'fake')
        broker._request = Mock(side_effect=[[{'id': str(i)} for i in range(100)], [{'id': 'last'}]])
        self.assertEqual(len(broker.account_activities('2026-12-10', '2026-12-12')), 101)
        self.assertIn('page_token=99', broker._request.call_args.args[1])
        market = AlpacaMarketData('fake', 'fake')
        market._get = Mock(side_effect=[{'bars': bars()[:1], 'next_page_token': 'next'}, {'bars': bars()[1:]}])
        self.assertEqual(len(market.daily_bars('SPY', '2026-12-10', '2026-12-12')), 2)
        self.assertIn('page_token=next', market._get.call_args.args[0])

    def test_runtime_collects_measurements_and_isolates_measurement_failure(self):
        observer, tracker, collector = Mock(), Mock(), Mock()
        observer.database.refresh_decision_analytics.return_value = {}
        tracker.refresh.side_effect = TimeoutError('market unavailable')
        collector.collect.return_value = {'evaluated': 2}
        with patch('finance_ai.runtime.supervise', return_value={'status': 'ok'}):
            result = ContinuousRuntime(observer, performance_tracker=tracker, forecast_collector=collector).run_once()
        self.assertEqual(result['performance'], {'status': 'error', 'error': 'TimeoutError'})
        self.assertEqual(result['forecast_evaluation'], {'evaluated': 2})
        self.assertEqual(result['paper']['status'], 'not_configured')
        observer.database.set_execution_frozen.assert_not_called()


if __name__ == '__main__':
    unittest.main()
