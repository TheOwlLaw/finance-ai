from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
from finance_ai.leadership_forward import evaluate, FUNDS
from finance_ai.timeutils import parse_timestamp


class ForwardTests(TestCase):
    def test_register_and_replay(self):
        plan = dict(first='2026-12-17',last='2026-12-17',sessions=1,bps=10,orders=False,feed='sip')
        calendar = [dict(date=plan['first'],open='09:30',close='16:00')]
        market = Mock(feed='sip')
        market.daily_bars_batch.return_value = {s:[dict(t='2026-12-17T05:00:00Z',o=100,c=c)]
                                                for s,c in zip(FUNDS,[100,90,110])}
        with TemporaryDirectory() as tmp:
            def run(t):
                return evaluate(plan,calendar,Path(tmp),market,parse_timestamp('2026-12-17T'+t+'Z'))
            with self.assertRaises(ValueError):
                run('14:30:00')
            self.assertEqual(run('14:29:59')['completed'],0)
            self.assertEqual(run('21:15:59')['completed'],0)
            market.daily_bars_batch.assert_not_called()
            result = run('21:16:00')
            self.assertAlmostEqual(result['returns']['control'],1.05*999/1001-1)
            self.assertAlmostEqual(result['returns']['mix'],999/1001-1)
            self.assertAlmostEqual(result['drawdown']['RSP'],.9*999/1001-1)
            self.assertEqual(result,run('21:17:00'))
            import json
            archive = Path(tmp) / '2026-12-17.json'
            original = archive.read_bytes()
            for time in ('21:15:59', '21:17:01'):
                record = json.loads(original)
                record['checked'] = '2026-12-17T' + time + 'Z'
                archive.write_text(json.dumps(record))
                with self.assertRaisesRegex(ValueError, 'archive check time'):
                    run('21:17:00')
            archive.write_bytes(original)
            market.daily_bars_batch.assert_called_once()
            plan['bps']=0
            with self.assertRaises(ValueError):
                run('21:18:00')

    def test_worker_catchup_and_calendar_guard(self):
        import json
        from unittest.mock import patch
        from finance_ai.leadership_forward import refresh, digest
        plan = dict(first='2026-12-17',last='2026-12-18',sessions=2,bps=10,orders=False,feed='sip')
        calendar = [dict(date=d,open='09:30',close='16:00') for d in (plan['first'],plan['last'])]
        market = Mock(feed='sip')
        broker = Mock()
        market.daily_bars_batch.return_value = {s:[dict(t=d['date']+'T05:00:00Z',o=100,c=101)
                                                  for d in calendar] for s in FUNDS}
        with TemporaryDirectory() as tmp,patch('finance_ai.leadership_forward.utc_now') as clock:
            root = Path(tmp)
            (root/'config').mkdir()
            (root/'config/leadership_mix_forward_v1.json').write_text(json.dumps(plan))
            directory = root/'research_runs/leadership-mix-forward-v1'
            clock.return_value = parse_timestamp('2026-12-17T12:00:00Z')
            result = evaluate(plan,calendar,directory,market,clock.return_value)
            with patch('finance_ai.leadership_forward.REGISTRATION',result['registration']):
                self.assertEqual(refresh(root,broker,market)['completed'],0)
                self.assertEqual(broker.mock_calls,[])
                clock.return_value = parse_timestamp('2026-12-18T21:17:00Z')
                broker.calendar.return_value = calendar[:1]
                with self.assertRaisesRegex(ValueError,'calendar changed'):
                    refresh(root,broker,market)
                market.daily_bars_batch.assert_not_called()
                broker.calendar.return_value = calendar
                broker.clock.return_value = dict(timestamp=clock.return_value.isoformat())
                final = refresh(root,broker,market)
                self.assertEqual((final['completed'],final['status']),(2,'complete'))
                self.assertEqual(refresh(root,broker,market),final)
                market.daily_bars_batch.assert_called_once()
