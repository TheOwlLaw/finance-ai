from datetime import timedelta
from unittest import TestCase
from unittest.mock import Mock, patch

from finance_ai.inventory_study import measure, screen, signal, URL, digest, parse_timestamp


class InventoryStudyTests(TestCase):
    now = parse_timestamp('2026-12-16T15:30:00Z')

    def test_latency_and_first_capture(self):
        plan = dict(first_release='2026-12-16')
        stats = dict(week='2026-12-11',released=self.now.isoformat(),deviation=1)
        def check(delay):
            data = dict(url=URL,observed=(self.now+timedelta(seconds=delay)).isoformat(),payload={})
            with patch('finance_ai.inventory_study.summarize',return_value=stats):
                return signal(dict(data=data,sha=digest(data)),stats['week'],plan,self.now+timedelta(hours=2))
        self.assertEqual(check(901),'late')
        self.assertEqual(check(900)['entry'],'2026-12-16T16:01:00+00:00')
        self.assertEqual(check(0)['group'],'above')
        stats['deviation'] = 0
        self.assertEqual(check(0),'tie')

    def test_settlement_boundary_and_costs(self):
        broker,market = Mock(),Mock(feed='sip')
        broker.calendar.return_value=[dict(date='2026-12-16',open='09:30',close='16:00')]
        call = dict(entry=self.now.isoformat())
        ready = self.now+timedelta(minutes=76)
        self.assertIsNone(measure(call,broker,market,ready-timedelta(seconds=1)))
        broker.calendar.assert_not_called()
        market.minute_bars.side_effect=lambda s,a,b:[dict(t=a,o=100),dict(t=b,c=102 if s=='DBC' else 101)]
        self.assertAlmostEqual(measure(call,broker,market,ready)['excess'],1.02*.999/1.001-1.01)
        market.minute_bars.side_effect=lambda s,a,b:[dict(t=a,o=100)]
        with self.assertRaises(ValueError):
            measure(call,broker,market,ready)
        broker.calendar.return_value[0]['close']='11:00'
        self.assertEqual(measure(call,broker,market,ready)['status'],'outside_session')

    def test_both_groups_must_work(self):
        rows = [dict(call=dict(group='above'),excess=-.01)]*20+[dict(call=dict(group='below'),excess=.01)]*10
        self.assertEqual(screen(rows[:-1])['status'],'insufficient_evidence')
        self.assertEqual(screen(rows)['status'],'descriptive_pass')
        rows[0]=dict(call=dict(group='above'),excess=.25)
        self.assertEqual(screen(rows)['status'],'unsupported')

    def test_cost_only_bearish_results_cannot_pass(self):
        from finance_ai.inventory_study import comparison
        def score(group, close):
            return dict(call=dict(group=group),excess=close*.999/1.001-1,
                        prices=dict(DBC=dict(open=1,close=close),SPY=dict(open=1,close=1)))
        rows = [score('above',1.001) for _ in range(15)]+[score('below',1.01) for _ in range(15)]
        result = comparison(rows)
        self.assertEqual(result['net_status'],'descriptive_pass')
        self.assertEqual(result['direction_status'],'unsupported')
        self.assertEqual(result['status'],'unsupported')
        self.assertEqual(result['groups']['above']['sign_changes'],15)
        self.assertEqual(result['groups']['above']['gross_correct'],0)
        rows[:15] = [score('above',.99) for _ in range(15)]
        self.assertEqual(comparison(rows)['status'],'descriptive_pass')
        rows[0]['excess'] = -.5
        with self.assertRaises(ValueError):
            comparison(rows)

    def test_ties_are_not_price_wins(self):
        from finance_ai.inventory_study import comparison
        prices = dict(DBC=dict(open=100,close=100),SPY=dict(open=200,close=200))
        result = comparison([dict(call=dict(group='above'),prices=prices,excess=.999/1.001-1)])
        self.assertEqual(result['groups']['above']['gross_correct'],0)
        self.assertEqual(result['groups']['above']['sign_changes'],1)
