from unittest import TestCase
from analysis.dbc_distributions import audit


class CashCheck(TestCase):
    def setUp(self):
        self.days = ["2026-12-18","2026-12-21","2026-12-22"]
        self.bars = {"DBC":{day:{"c":100} for day in self.days}}

    def test_ex_date_entitlement_is_strict_at_start(self):
        actions = [("cash_dividends",dict(symbol="DBC",id=d,ex_date=d,special=False,rate=1))
                   for d in self.days+["2026-12-23"]]
        self.assertEqual(audit(self.days,self.bars,self.bars,actions,2)["DBC"],(0,2,0))
        self.assertEqual(audit(self.days,self.bars,self.bars,actions,1)["DBC"],(0,1,0))
        with self.assertRaises(ValueError):
            audit(self.days,self.bars,self.bars,actions*2,2)

    def test_unknown_action_requires_review(self):
        with self.assertRaises(ValueError):
            audit(self.days,self.bars,self.bars,[("splits",{})],2)
