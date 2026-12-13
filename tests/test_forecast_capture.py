from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from finance_ai.forecast_capture import forecast_bar_times, paired_minute_score, ForecastOutcomeCollector
from finance_ai.storage import Database

UTC = timezone.utc
DECISION = datetime(2026, 12, 10, 15, 0, 30, tzinfo=UTC)


def prediction():
    return {'as_of': DECISION.isoformat(), 'created_at': DECISION.isoformat(),
            'label': 'LONG_CANDIDATE', 'horizon_seconds': 60}


def bars(a=100, b=102):
    return [{'t': '2026-12-10T15:01:00Z', 'c': a}, {'t': '2026-12-10T15:02:00Z', 'c': b}]


class ForecastCaptureTests(unittest.TestCase):
    def test_entry_follows_both_decision_and_archival(self):
        entry, exit = forecast_bar_times(DECISION, DECISION + timedelta(minutes=5), 60)
        self.assertEqual(entry, datetime(2026, 12, 10, 15, 6, tzinfo=UTC))
        self.assertEqual(exit - entry, timedelta(minutes=1))

    def test_scores_synchronized_postdecision_closes(self):
        result = paired_minute_score(prediction(), bars(), bars(100, 103))
        self.assertAlmostEqual(result['net_excess_return'], -.011)
        self.assertEqual(result['entry_price_time'], '2026-12-10T15:02:00.000000+00:00')

    def test_nearby_bar_is_not_substituted_for_missing_endpoint(self):
        self.assertIsNone(paired_minute_score(prediction(), bars()[:1], bars()))
        self.assertIsNone(paired_minute_score(prediction(), bars(), [{'t': '2026-12-10T15:03:00Z', 'c': 100}]))

    def test_subminute_and_naive_predictions_are_rejected(self):
        with self.assertRaises(ValueError):
            forecast_bar_times(DECISION, DECISION, 90)
        with self.assertRaises(ValueError):
            forecast_bar_times(DECISION.replace(tzinfo=None), DECISION, 60)

    def test_collector_is_idempotent_and_preserves_attempts(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Database(Path(directory) / 'test.sqlite3')
            database.initialize()
            with database.connect() as connection:
                # The event foreign key is unrelated to this evaluator's price logic.
                connection.execute('PRAGMA foreign_keys=OFF')
                connection.execute('''INSERT INTO predictions
                    (id,event_id,symbol,created_at,as_of,label,horizon_seconds,confidence,rationale)
                    VALUES (1,1,'AAPL',?,?,'LONG_CANDIDATE',60,.8,'test')''',
                    (DECISION.isoformat(), DECISION.isoformat()))
            market = Mock()
            market.feed = 'iex'
            market.minute_bars.return_value = []
            collector = ForecastOutcomeCollector(database, market)
            now = DECISION + timedelta(hours=1)
            self.assertEqual(collector.collect(now)['missing_bars'], 1)
            self.assertEqual(collector.summary()['coverage'], {'missing_bars': 1})
            # Retry after one hour, with newly available data. Both requests
            # include adjacent endpoints to exercise inclusive API windows.
            market.minute_bars.return_value = bars()
            self.assertEqual(collector.collect(now+timedelta(hours=2))['evaluated'], 1)
            calls = market.minute_bars.call_count
            self.assertEqual(collector.collect(now+timedelta(hours=4))['evaluated'], 0)
            self.assertEqual(market.minute_bars.call_count, calls)
            self.assertEqual(collector.summary()['evaluated_predictions'], 1)
            with database.connect() as connection:
                self.assertEqual(connection.execute('SELECT COUNT(*) FROM forecast_pair_attempts').fetchone()[0], 2)

    def test_incomplete_exit_bar_is_not_scored(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Database(Path(directory) / 'test.sqlite3')
            database.initialize()
            with database.connect() as connection:
                connection.execute('PRAGMA foreign_keys=OFF')
                connection.execute('''INSERT INTO predictions
                    (id,event_id,symbol,created_at,as_of,label,horizon_seconds,confidence,rationale)
                    VALUES (1,1,'AAPL',?,?,'LONG_CANDIDATE',60,.8,'test')''',
                    (DECISION.isoformat(), DECISION.isoformat()))
            market = Mock(feed='iex')
            result = ForecastOutcomeCollector(database, market).collect(DECISION + timedelta(minutes=1))
            self.assertEqual(result['evaluated'], 0)
            market.minute_bars.assert_not_called()


if __name__ == '__main__':
    unittest.main()
