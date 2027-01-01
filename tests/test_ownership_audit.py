from datetime import date
import unittest

from finance_ai.ownership_audit import trades
from finance_ai.ownership_forward import score


class OwnershipAuditTests(unittest.TestCase):
    day = date(2026,12,17)
    row = 'Fund 12/11/26 Open market purchase 1,234 $10.50'

    def test_cutoff_and_sales(self):
        detail = trades(self.row+' Fund 12/10/26 Open market purchase 30 $1 '
                        'Fund 12/17/2026 Open market sale 22 $11',self.day)
        self.assertEqual(detail,dict(parsed=3,last='2026-12-17',recent_buys=1234,
                                     recent_sales=22,purchase_value=12957,average=10.5))

    def test_ambiguous(self):
        for text in ('Holding 1,234 shares',self.row+' '+self.row,self.row+' open market sale unknown'):
            self.assertIsNone(trades(text,self.day))
        with self.assertRaises(ValueError):
            trades(self.row.replace('12/11','12/18'),self.day)

    def test_costs(self):
        rows = {s:[dict(o=100,c=c)] for s,c in [('AD',102),('SPY',101)]}
        self.assertAlmostEqual(score([0],rows,10)['excess'],.01*.999/1.001)
