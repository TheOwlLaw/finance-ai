from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from finance_ai.headline_study import refresh
from finance_ai.timeutils import parse_timestamp


class StudyTests(TestCase):
    def test_forward_only_then_costs_and_retry(self):
        now = parse_timestamp('2026-12-16T14:16:00Z')
        broker,news,market = Mock(),Mock(),Mock()
        broker.calendar.return_value = [dict(date=d,open='09:30',close='16:00') for d in ('2026-12-16','2026-12-17')]
        row = dict(id=1,headline='AMD raises revenue guidance',symbols=['AMD'],created_at=now.isoformat(),url='https://example.org/a')
        news._get.return_value = dict(news=[row,dict(row,id=2),dict(row,id=3,symbols=['MSFT'],headline='MSFT may win contract'),
            dict(row,id=4,symbols=['MSFT','OTHER']),dict(row,id=5,symbols=['PFE'],created_at=(now-timedelta(hours=1)).isoformat())])
        with TemporaryDirectory() as tmp,patch('finance_ai.tagged_news.utc_now',return_value=now),patch(
                'finance_ai.headline_study.utc_now',return_value=now) as clock:
            def check():
                return {r['cohort']:r for r in refresh(Path.cwd(),Path(tmp)/'test',broker,news,market)['study']}
            first = check()
            self.assertEqual(first['positive']['calls'],1)
            self.assertEqual(first['comparison']['calls'],1)
            clock.return_value = now+timedelta(hours=8)
            self.assertEqual(check()['positive']['scored'],0)
            market.daily_bars.assert_not_called()
            clock.return_value = now+timedelta(hours=32)
            market.daily_bars.return_value = []
            self.assertEqual(check()['positive']['scored'],0)
            market.daily_bars.side_effect = lambda s,d,end:[dict(t=d+'T05:00:00Z',o=100,c=110 if s=='AMD' else 100)]
            self.assertEqual(check()['comparison']['scored'],1)
            self.assertAlmostEqual(check()['positive']['mean_excess'],1.1*.999/1.001-1)
            broker.calendar.assert_called_once()

    def test_rating_is_separate_from_first_company_story(self):
        now = parse_timestamp('2026-12-16T14:00:00Z')
        broker, news, market = Mock(), Mock(), Mock()
        broker.calendar.return_value = [dict(date='2026-12-16', open='09:30', close='16:00')]
        row = dict(id=1, headline='Pfizer launches product', symbols=['PFE'],
                   created_at=now.isoformat(), url='https://example.org/a')
        news._get.return_value = dict(news=[row,
            dict(row,id=2,headline='HSBC Upgrades Pfizer to Buy'),
            dict(row,id=3,headline='Other Bank Downgrades Pfizer to Sell'),
            dict(row,id=4,headline='JPMorgan Upgrades Roblox Corporation to Buy',symbols=['JPM'])])
        with TemporaryDirectory() as tmp, patch('finance_ai.tagged_news.utc_now',return_value=now), patch(
                'finance_ai.headline_study.utc_now',return_value=now) as clock:
            def check():
                return {r['cohort']:r for r in refresh(Path.cwd(),Path(tmp)/'db',broker,news,market)['study']}
            first = check()
            self.assertEqual(set(first), {'comparison','upgrade'})
            self.assertEqual(first['comparison']['calls'],2)
            self.assertEqual(first['upgrade']['calls'],1)
            clock.return_value = now + timedelta(hours=8)
            market.daily_bars.side_effect = lambda s,d,end:[dict(t=d+'T05:00:00Z',o=100,c=102 if s=='PFE' else 100)]
            for _ in range(3):
                result = check()
            self.assertEqual(result['comparison']['scored'],2)
            self.assertAlmostEqual(result['upgrade']['mean_excess'],1.02*.999/1.001-1)

    def test_rating_target_and_direction(self):
        import json
        from finance_ai.headline_study import rating_change
        plan = json.loads(Path('config/issuer_headline_v2.json').read_text())
        self.assertEqual(rating_change(plan,'COST','Jefferies Downgrades Costco Wholesale to Hold From Buy'),'downgrade')
        for title in ('JPMorgan Upgrades Roblox Corporation to Buy', 'Bank May Upgrade JPMorgan to Buy',
                      'Bank Upgrades JPMorgan to Buy?', 'Bank Upgrades JPMorgan Funds to Buy'):
            self.assertIsNone(rating_change(plan,'JPM',title))
