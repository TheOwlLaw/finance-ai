from datetime import date, timedelta
from unittest import TestCase
from analysis.trial_cash_replay import hold


class CashReplay(TestCase):
    def test_open_and_end_entitlement(self):
        days = [(date(2026,1,1)+timedelta(days=i)).isoformat() for i in range(63)]
        raw = {s:{days[0]:dict(o=p),days[-1]:dict(c=p)} for s,p in (("SPY",100),("DBC",25))}
        actions = [("cash_dividends",dict(id=str(i),symbol=s,rate=r,ex_date=d,special=False))
                   for i,(s,r,d) in enumerate([("DBC",3,days[0]),("DBC",1,days[-1]),
                                              ("SPY",2,days[1])])]
        result = hold(days,raw,raw,actions)
        self.assertAlmostEqual(result["cash"],2)
        self.assertEqual(result["price"],0)
        with self.assertRaises(ValueError):
            hold(days,raw,raw,actions+actions)
        with self.assertRaises(ValueError):
            hold(days[1:],raw,raw,actions)
