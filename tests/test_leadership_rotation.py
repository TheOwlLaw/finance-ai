import unittest
from finance_ai.leadership_rotation import FUNDS, replay, signal


class LeadershipTests(unittest.TestCase):
    def setUp(self):
        self.days = list(range(90))
        self.p = {s:{i:dict(c=100,o=100) for i in self.days} for s in FUNDS}

    def test_relative_strength_in_decline(self):
        self.p['SPY'][63]['c'] = 80
        self.p['RSP'][63]['c'] = 90
        self.assertEqual(signal(self.p,self.days,63),('RSP',.125))
        with self.assertRaises(ValueError):
            signal(self.p,self.days,62)

    def test_no_entry_close_lookahead_and_switch_costs(self):
        self.p['RSP'][64]['c'] = 120
        self.p['RSP'][84]['c'] = 110
        self.p['QQQ'][85]['o'] = 105
        self.p['RSP'][85]['o'] = 115
        self.p['RSP'][89]['c'] = 125
        r = replay(self.p,self.days,64,90,0,10)
        self.assertEqual(r['switches'],1)
        self.assertAlmostEqual(r['strategy'],1.05*125/115*(999/1001)**2-1)
        self.assertAlmostEqual(r['mix'],1.125*999/1001-1)

    def test_partial_last_window_and_stable_hold(self):
        r = replay(self.p,self.days,64,89,2,30)
        self.assertEqual(r['switches'],0)
        self.assertAlmostEqual(r['strategy'],997/1003-1)
        self.assertEqual(r['strategy'],r['QQQ'])
