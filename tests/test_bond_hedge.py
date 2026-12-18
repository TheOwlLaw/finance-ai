import unittest
from datetime import date, timedelta
from finance_ai.bond_hedge import episodes, signal


def path(drift, loading):
    prices = [100]
    for i in range(63):
        prices.append(prices[-1]*(1+drift+loading*(-1)**i))
    return prices


class HedgeTests(unittest.TestCase):
    def test_cash_and_treasury(self):
        stock = path(-.002,.001)
        for bond, expected in [(path(.002,-.001),'IEF'),(path(.002,.001),None),
                               (path(-.002,-.001),None),([100]*64,None)]:
            self.assertEqual(signal(dict(SPY=stock,IEF=bond))['guarded'], expected)
        self.assertEqual(signal(dict(SPY=path(.002,.001),IEF=[100]*64))['guarded'],'SPY')
        with self.assertRaises(ValueError):
            signal(dict(SPY=stock[:-1],IEF=stock))

    def test_future_close_does_not_change_first_trade(self):
        days = [(date(2018,1,1)+timedelta(days=i)).isoformat() for i in range(85)]
        prices = dict(SPY=path(-.002,.001),IEF=path(.002,-.001))
        bars = {s:{d:dict(o=100,c=c) for d,c in zip(days,v+[100]*21)} for s,v in prices.items()}
        self.assertFalse(episodes(days[:-1],bars)['IEF'])
        bars['IEF'][days[-1]]['c'] = 90
        trade, = episodes(days,bars)['IEF']
        self.assertEqual(trade['entry'],days[64])
        self.assertEqual(trade['exit'],days[-1])
        self.assertLess(trade['ief'],-.10)
