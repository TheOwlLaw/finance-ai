from datetime import datetime, timedelta
from unittest import TestCase
from unittest.mock import Mock, patch
from finance_ai.cross_market import features
from finance_ai.cross_market_score import score
from finance_ai.strategy_experiment import digest, NY


class ShadowTests(TestCase):
    def test_weak_recent_trend(self):
        closes = [100]+[150]*105+list(range(140,119,-1))
        row = features(closes,[10]*20+[25])
        self.assertGreater(row['returns']['126'],0)
        self.assertEqual(row['relative_volume'],2.5)
        self.assertFalse(row['eligible'])

    def test_maturity_cost_and_late_signal(self):
        start = datetime(2026,1,5,9,30,tzinfo=NY)
        days = [dict(date=(start+timedelta(days=i)).date().isoformat(),open='09:30',close='16:00') for i in range(21)]
        result = dict(target='IEF',original=None)
        p = dict(observed=(start-timedelta(hours=2)).isoformat(),next_open=start.isoformat(),plan={},strategy={},
                 bars={},days=[],result=result)
        saved = dict(payload=p,sha=digest(p))
        market = Mock()
        market.daily_bars.side_effect=lambda s,*args:[dict(t=d['date']+'T05:00:00Z',o=100,h=110,l=100,
                                                          c=110 if s=='IEF' else 100) for d in days]
        with patch('finance_ai.cross_market_score.forecast',return_value=result):
            self.assertEqual(score(saved,days,start,market)['completed'],0)
            market.daily_bars.assert_not_called()
            r=score(saved,days,start+timedelta(days=22),market)
            self.assertAlmostEqual(r['excess'],.1*.999/1.001)
            self.assertEqual(r['returns']['momentum'],0)
            p['observed']=start.isoformat()
            with self.assertRaises(ValueError):
                score(dict(payload=p,sha=digest(p)),days,start,market)
