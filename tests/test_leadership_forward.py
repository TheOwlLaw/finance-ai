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
            market.daily_bars_batch.assert_called_once()
            plan['bps']=0
            with self.assertRaises(ValueError):
                run('21:18:00')
