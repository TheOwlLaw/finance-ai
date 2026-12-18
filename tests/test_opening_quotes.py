from datetime import timedelta
from unittest import TestCase
from unittest.mock import Mock

from finance_ai.opening_quotes import delayed_buys, paired, quotes, sample
from finance_ai.timeutils import parse_timestamp


class OpeningTests(TestCase):
    now = parse_timestamp('2026-12-15T14:35:00Z')
    plan = dict(max_quote_age_seconds=15,max_spread_bps=15)

    def test_no_future_or_same_tick_and_no_fallback_to_better_price(self):
        def q(offset,ask):
            return dict(t=(self.now+timedelta(seconds=offset)).isoformat(),bp=100,ap=ask)
        rows = [q(-15,100.01), q(1,101), q(3,100.01)]
        times = [self.now+timedelta(seconds=i) for i in range(5)]
        self.assertEqual(sample(rows,times,'SPY',self.plan)['status'],
                         ['ok','invalid_or_stale','spread','spread','ok'])
        self.assertEqual(sample([],times,'SPY',self.plan)['status'],['missing']*5)
        with self.assertRaises(ValueError):
            sample(rows[::-1],times,'SPY',self.plan)

    def test_repeat_excludes_tail_and_requires_both(self):
        result = paired(['ok','spread','ok','ok'],['ok','ok','ok','missing'],2)
        self.assertEqual(result,dict(samples=4,both=2,repeat_samples=2,initial_passes=1,both_twice=1))

    def test_repeated_token_rejected(self):
        market = Mock()
        market._get.return_value = dict(quotes=[],next_page_token='repeated')
        with self.assertRaises(ValueError):
            list(quotes(market,'SPY',self.now,self.now+timedelta(minutes=10)))
        self.assertEqual(market._get.call_count,2)

    def test_delayed_ask_uses_initial_midpoint_and_excludes_failed_pairs(self):
        legs = {s:dict(status=['ok']*3,observations=[[99,101],[100,100.10],[100,102]])
                for s in ('DBC','SPY')}
        legs['SPY']['status'][2]='spread'
        result = delayed_buys(legs,lag=1)
        self.assertEqual(result['valid'],1)
        self.assertEqual(result['cost_bps']['DBC'],dict(over=0,median=10,p95=10))
        legs['DBC']['observations'][1][1]=100.11
        self.assertEqual(delayed_buys(legs,1)['cost_bps']['DBC']['over'],1)
        legs['DBC']['status'][0]='missing'
        self.assertIsNone(delayed_buys(legs,1)['cost_bps']['SPY']['p95'])


class ReplayTimingTests(TestCase):
    def test_wait_until_data_delay_elapsed(self):
        from finance_ai.opening_quotes import require_elapsed
        end = parse_timestamp('2026-12-17T09:45:00-05:00')
        ready = parse_timestamp('2026-12-17T15:01:00Z')
        with self.assertRaises(ValueError):
            require_elapsed(end, ready - timedelta(seconds=1))
        require_elapsed(end, ready)
