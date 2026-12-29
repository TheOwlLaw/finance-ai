from unittest import TestCase
from analysis.selector_horizon import orders,stats,close_floor


class HorizonTests(TestCase):
    def test_trade_day_vote_excludes_following_close(self):
        days = list(range(30))
        daily = {24:"SPY",25:"Momentum",26:"QQQ",27:"QQQ"}
        result = orders(days,{25:("DBC",False)},daily,25,4,2)
        self.assertEqual(result,{25:("DBC",False),27:("QQQ",False)})
        with self.assertRaises(ValueError):
            orders(days,{},daily,24,4,2)

    def test_floor_retained_after_recovery(self):
        bars = {"QQQ":{0:dict(o=100,c=74),1:dict(o=110,c=120)}}
        end = 1.10*.999/1.001-1
        schedule = {0:("QQQ",False),1:(None,False)}
        self.assertAlmostEqual(close_floor([0,1],bars,schedule,10,end),.74/1.001)
        with self.assertRaises(ValueError):
            close_floor([0,1],bars,schedule,10,0)

    def test_ties_are_separate(self):
        result = stats([dict(SPY=v) for v in [1,0,-1,1e-12]],"SPY",2)
        self.assertEqual((result["win_rate"],result["ties"],result["losses"]),(25,50,25))
