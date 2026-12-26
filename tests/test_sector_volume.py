import unittest

from finance_ai.sector_volume import classify, episodes, FUNDS, SECTORS
from finance_ai.sector_volume_forward import score


class SectorVolumeTests(unittest.TestCase):
    def setUp(self):
        self.raw = {s: [dict(o=100, c=100, v=10) for i in range(61)]
                    for s in [*FUNDS, *SECTORS]}
        for s in ['SPY', *SECTORS]:
            for i in range(48,61):
                self.raw[s][i]['c'] = 80+i-48
        for s in SECTORS[:5]:
            self.raw[s][50]['v'] = 11

    def test_threshold(self):
        self.assertEqual(classify(self.raw,50)['strong'],SECTORS[:5])
        self.raw['SPY'][51]['c'] = 1000
        self.assertTrue(classify(self.raw,50)['rally'])
        self.assertFalse(classify(self.raw,51)['rally'])

    def test_spacing_and_repeat(self):
        self.assertEqual([r['index'] for r in episodes(self.raw)], [49,54])
        repeated = episodes(self.raw,repeat=True)
        self.assertEqual([r['index'] for r in repeated], [50,55])
        self.assertTrue(repeated[0]['confirmed'])
        self.assertAlmostEqual(repeated[0]['SPY'],87*.999/100.1-1)

    def test_forecast_pending(self):
        self.assertIsNone(score([51],self.raw,10)['positive'])
        result = score(list(range(51,56)),self.raw,10)
        self.assertFalse(result['positive'])
        self.assertAlmostEqual(result['returns']['SPY'],episodes(self.raw,repeat=True)[0]['SPY'])

    def test_worker_waits_for_short_session_settlement(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock, patch
        from finance_ai.sector_volume_forward import evaluate, refresh
        from finance_ai.timeutils import parse_timestamp

        dates = ['2026-12-'+str(d) for d in (18,21,22,23,24)]
        calendar = [dict(date=d, open='09:30', close='16:00') for d in dates]
        calendar[-1]['close'] = '13:00'
        plan = dict(first=dates[0], last=dates[-1], sessions=5, orders=False, feed='sip', bps=10)
        broker, market = Mock(), Mock(feed='sip')
        broker.calendar.return_value = calendar
        with TemporaryDirectory() as tmp, patch('finance_ai.leadership_forward.utc_now') as clock:
            root = Path(tmp)
            (root/'config').mkdir()
            (root/'config/sector_volume_forward_v1.json').write_text(json.dumps(plan))
            directory = root/'research_runs/sector-volume-forward-v1'
            initial = evaluate(plan, calendar, directory, market, parse_timestamp('2026-12-17T21:00:00Z'))
            with patch('finance_ai.sector_volume_forward.REGISTRATION', initial['registration']):
                for stamp, count in [('18:15:59',4), ('18:16:00',5)]:
                    now = '2026-12-24T'+stamp+'Z'
                    clock.return_value = parse_timestamp(now)
                    broker.clock.return_value = dict(timestamp=now)
                    market.daily_bars_batch.return_value = {
                        s:[dict(t=d+'T05:00:00Z', o=100, c=105) for d in dates[:count]] for s in FUNDS}
                    result = refresh(root,broker,market)
                    self.assertEqual(result['completed'], count)
                    self.assertIs(result['positive'], None if count==4 else True)
                    self.assertEqual(result['status'], 'tracking' if count==4 else 'complete')
