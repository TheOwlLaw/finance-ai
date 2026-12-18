from unittest import TestCase
from unittest.mock import patch

from finance_ai.afternoon_costs import audit, components, at, FUNDS
from finance_ai.afternoon_breadth import SECTORS


class CostTests(TestCase):
    def test_spread_accounting(self):
        day='2026-12-16'
        prices=dict.fromkeys(SECTORS+['SPY'],1.)
        def quotes(t):
            return {s:dict(bid=100,ask=100.1 if s=='QQQ' else 100,
                           time=at(day,t).isoformat()) for s in FUNDS}
        row=dict(day=day,first=prices,last=prices,leaders=0,target='QQQ',
                 entry=quotes('12:59:59'),exit=quotes('15:49:59'),
                 returns=dict(SPY=0,RSP=0,QQQ=100/100.1-1))
        result=components(row)
        self.assertEqual(result['mid'],0)
        self.assertAlmostEqual(result['net'],result['spy_cost']-result['stock_cost'])
        with self.assertRaises(ValueError):
            components(dict(row,target='RSP'))

    @patch('finance_ai.afternoon_costs.components',side_effect=lambda row:row)
    def test_omissions(self, _):
        rows=[dict(day='2026-12-0'+str(i),mid=v,net=v,status='measured',stock_cost=0,spy_cost=0)
              for i,v in enumerate([-6,-4,2],1)]
        report,_ = audit(rows)
        self.assertEqual(report['net']['omit_worst_to_break_even'],2)
        self.assertEqual(report['net']['high'],-1)
        with self.assertRaises(ValueError):
            audit(rows+rows)
        with self.assertRaises(ValueError):
            audit(rows+[dict(day='2026-12-17')])
