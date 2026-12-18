from unittest import TestCase
from finance_ai.credit_confirmation import signals, selector


class CreditTests(TestCase):
    plan = dict(kind='momentum',lookback=126,symbols=['SPY','DBC'])

    def history(self):
        return {s:[100]*126+[last] for s,last in
                [('SPY',95),('HYG',101),('LQD',103),('DBC',110)]}

    def test_relative_credit_and_ties(self):
        h = self.history()
        self.assertAlmostEqual(signals(h)[1],101/103-1)
        self.assertEqual(selector('both')(h,self.plan),'DBC')
        h['LQD'][-1] = 101
        self.assertEqual(selector('both')(h,self.plan),'SPY')
        self.assertEqual(selector('equity')(h,self.plan),'DBC')

    def test_cash_and_disagreement(self):
        h = self.history()
        h['DBC'][-1] = 91
        self.assertIsNone(selector('both')(h,self.plan))
        h['SPY'][-1] = 100
        self.assertEqual(selector('both')(h,self.plan),'SPY')
        self.assertIsNone(selector('credit')(h,self.plan))

    def test_short_window_rejected(self):
        h = self.history()
        h['HYG'] = h['HYG'][-21:]
        with self.assertRaises(ValueError):
            signals(h)

    def test_nonoverlap_and_exact_forward_endpoints(self):
        from finance_ai.credit_confirmation import dbc_episodes
        from datetime import date,timedelta
        days = [(date(2020,1,1)+timedelta(days=i)).isoformat() for i in range(169)]
        bars = {s:{d:dict(o=100+i,c=300+i*k) for i,d in enumerate(days)}
                for s,k in [('DBC',1),('SPY',-1),('HYG',-1),('LQD',0)]}
        episodes = dbc_episodes(days,bars,dict(self.plan,rebalance_sessions=21))
        self.assertEqual([e[:3] for e in episodes],[(days[126],days[127],days[147]),
                                                   (days[147],days[148],days[168])])
        self.assertAlmostEqual(episodes[0][3],447/227)
        self.assertAlmostEqual(episodes[0][4],153/227)
