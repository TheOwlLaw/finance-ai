from datetime import date, timedelta
from unittest import TestCase
from finance_ai.timing_control import audit, fills, shifted_net


class TimingTests(TestCase):
    def test_switches_cash_and_terminal_sale(self):
        prices = [dict(A=100),dict(A=110),dict(A=120,B=20),dict(B=40),dict(A=50)]
        targets = ['A','A','B',None,'A']
        self.assertEqual(fills(targets),6)
        self.assertEqual(fills(targets[1:]+targets[:1]),6)
        self.assertEqual(fills(targets[2:]+targets[:2]),4)
        self.assertAlmostEqual(1+shifted_net(targets,prices,dict(A=75),10),
                               1.2*2*1.5*(.999/1.001)**3)

    def test_complete_blocks_and_ties(self):
        days = [(date(2025,1,1)+timedelta(days=i)).isoformat() for i in range(70)]
        bars = {'SPY':{d:dict(o=100+i,c=101+i) for i,d in enumerate(days)}}
        strategy = dict(name='synthetic',kind='momentum',lookback=2,rebalance_sessions=21,symbols=['SPY'])
        row = audit(days,bars,strategy,days[3],days[-1],10)
        self.assertEqual(row['end'],days[65])
        self.assertEqual(row['matched_count'],2)
        self.assertAlmostEqual(row['matched_gap'],0)
        self.assertEqual(row['fraction_beaten'],0)
        self.assertAlmostEqual(row['actual'],row['spy'])
