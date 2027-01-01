import json
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from finance_ai.cross_market_worker import ShadowRefresh, score_oldest
from finance_ai.cross_market import capture
from finance_ai.timeutils import utc_now


class WorkerTests(TestCase):
    def test_entry_reserved(self):
        broker = Mock()
        refresh = ShadowRefresh(Path.cwd(),broker,Mock())
        self.assertEqual(refresh((utc_now()+timedelta(minutes=30)).isoformat())['status'],'reserved_for_entry')
        broker.clock.assert_not_called()

    def test_premarket_uses_previous_day_and_keeps_first_capture(self):
        broker = Mock()
        broker.clock.return_value = dict(timestamp='2026-01-06T11:00:00Z',next_open='2026-01-06T14:30:00Z',is_open=False)
        broker.calendar.return_value = [dict(date='2026-01-05',close='16:00'),dict(date='2026-01-06',close='16:00')]
        plan = dict(id='test',symbols=['SPY'],sectors=[],context=[])
        market = Mock()
        market.daily_bars.return_value = []
        from finance_ai.timeutils import parse_timestamp
        with TemporaryDirectory() as temp, patch('finance_ai.cross_market.utc_now', return_value=parse_timestamp(
                broker.clock.return_value['timestamp'])), patch('finance_ai.cross_market.forecast',return_value=dict(day='2026-01-05')):
            first = capture(plan,{},broker,market,Path(temp))
            self.assertEqual(first,capture(plan,{},broker,market,Path(temp)))
            self.assertEqual(first[0].stem,'2026-01-05')
            market.daily_bars.assert_called_once()

    def test_mature_outcome_written_once(self):
        with TemporaryDirectory() as temp, patch('finance_ai.cross_market_worker.score') as score:
            directory = Path(temp)
            payload = dict(plan={},strategy={},result=dict(day='2026-01-05'),next_open='2026-01-06T14:30:00Z')
            (directory/'2026-01-05.json').write_text(json.dumps(dict(payload=payload,sha='test')))
            args = directory,{},{},Mock(),Mock(),utc_now()
            score.return_value = dict(status='pending')
            self.assertEqual(score_oldest(*args)['status'],'pending')
            score.return_value = dict(status='measured')
            self.assertEqual(score_oldest(*args)['status'],'measured')
            self.assertEqual(score_oldest(*args)['status'],'caught_up')
            self.assertEqual(score.call_count,2)
