from datetime import datetime, timezone
import json
from pathlib import Path
import unittest
from unittest.mock import Mock

from finance_ai.opening_comparison import compare, digest


class OpeningComparisonTests(unittest.TestCase):
    def setUp(self):
        self.payload = dict(next_open='2026-12-16T14:30:00Z', observed='2026-12-16T01:00:00Z',
                            result=dict(day='2026-12-15', original='DBC', target='IEF'))
        self.cfg = json.loads(Path('config/paper_trial_v1.json').read_bytes())
        self.broker = Mock()
        self.broker.calendar.return_value = [dict(date='2026-12-15'),
            dict(date='2026-12-16', open='09:30', close='16:00')]
        self.market = Mock(feed='sip')
        self.now = datetime(2026, 12, 16, 18, tzinfo=timezone.utc)

    def replay(self):
        record = dict(payload=self.payload, sha=digest(self.payload))
        return compare(record, self.cfg, self.broker, self.market, self.now)

    def test_spread_and_unique_symbols(self):
        self.payload['result']['target'] = 'SPY'
        self.market._get.side_effect = [
            {'quotes':[{'bp':price, 'ap':price+.01, 'bs':1, 'as':1, 't':'2026-12-16T'+stamp+'Z'}]}
            for stamp, price in [('14:35:59',100),('14:35:59',101),('16:59:59',102),('16:59:59',99)]]
        result = self.replay()
        self.assertAlmostEqual(result['returns']['SPY'], 102/100.01-1)
        self.assertAlmostEqual(result['returns']['DBC'], 99/101.01-1)
        self.assertEqual(self.market._get.call_count, 4)

    def test_late_forecast(self):
        self.payload['observed'] = self.payload['next_open']
        with self.assertRaisesRegex(ValueError, 'pre-open'):
            self.replay()
        self.market._get.assert_not_called()

    def test_skipped_session(self):
        self.broker.calendar.return_value.insert(1, dict(date='extra'))
        with self.assertRaisesRegex(ValueError, 'consecutive'):
            self.replay()
        self.market._get.assert_not_called()

    def test_short_session_close(self):
        self.broker.calendar.return_value[-1]['close'] = '13:00'
        record = dict(payload=self.payload, sha=digest(self.payload))
        with self.assertRaisesRegex(ValueError, 'closing quotes'):
            compare(record, self.cfg, self.broker, self.market, self.now, closing=True)
        self.market._get.assert_not_called()
        self.market._get.side_effect = [
            {'quotes':[{'bp':100, 'ap':100.01, 'bs':1, 'as':1, 't':'2026-12-16T'+stamp+'Z'}]}
            for stamp in ['14:35:59']*3 + ['17:59:54']*3]
        result = compare(record, self.cfg, self.broker, self.market,
                         self.now.replace(minute=16), closing=True)
        self.assertEqual(result['end'], '2026-12-16T12:59:55-05:00')
        self.assertAlmostEqual(result['returns']['DBC'], 100/100.01-1)
