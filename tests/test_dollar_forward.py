from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
import json

from finance_ai.dollar_forward import FUNDS, evaluate, refresh, score
from finance_ai.timeutils import parse_timestamp


class DollarForwardTests(TestCase):
    def test_worker_uses_only_completed_sessions_and_validates_archive(self):
        plan = dict(first='2026-12-17',last='2026-12-18',sessions=2,bps=10,orders=False,feed='sip')
        calendar = [dict(date=d,open='09:30',close='16:00') for d in (plan['first'],plan['last'])]
        market = Mock(feed='sip')
        broker = Mock()
        broker.calendar.return_value = calendar
        with TemporaryDirectory() as tmp, patch('finance_ai.leadership_forward.utc_now') as clock:
            root = Path(tmp)
            (root/'config').mkdir()
            (root/'config/dollar_forward_v1.json').write_text(json.dumps(plan))
            directory = root/'research_runs/dollar-forward-v1'
            clock.return_value = parse_timestamp('2026-12-17T12:00:00Z')
            record = evaluate(plan,calendar,directory,market,clock.return_value,funds=FUNDS,score=score)
            with patch('finance_ai.dollar_forward.REGISTRATION',record['registration']):
                clock.return_value = parse_timestamp('2026-12-17T21:15:59Z')
                self.assertEqual(refresh(root,broker,market)['completed'],0)
                self.assertFalse(broker.mock_calls or market.mock_calls)
                clock.return_value = parse_timestamp('2026-12-18T21:16:00Z')
                broker.clock.return_value = dict(timestamp=clock.return_value.isoformat())
                market.daily_bars_batch.return_value = {
                    s:[dict(t='2026-12-17T05:00:00Z',o=100,c=105),
                       dict(t='2026-12-18T05:00:00Z',o=102,c=end)]
                    for s,end in [('SPY',110),('DBC',95)]}
                result = refresh(root,broker,market)
                self.assertEqual(result['status'],'complete')
                self.assertAlmostEqual(result['excess'],.15*999/1001)
                self.assertEqual(refresh(root,broker,market),result)
                self.assertEqual([c[0] for c in broker.mock_calls],['calendar','clock'])
                market.daily_bars_batch.assert_called_once()
                (directory/'2026-12-18.json').write_text('{"registration":"bad"}')
                with self.assertRaises(ValueError):
                    refresh(root,broker,market)
