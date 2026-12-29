from unittest import TestCase
from analysis.spy_protection import decisions, missed_moves


class ProtectionTests(TestCase):
    def test_streak_and_next_open(self):
        days = list(range(221))
        bars = {s:{d:dict(c=100) for d in days} for s in ("IEF","GLD","SPY")}
        for d in days[199:220]:
            bars["SPY"][d]["c"] = 90
        bars["GLD"][219]["c"] = 105
        self.assertEqual(list(decisions(days,bars)),[(220,"GLD",21),(None,"SPY",0)])
        bars["GLD"][219]["c"] = 100
        self.assertEqual(next(decisions(days,bars)),(220,None,21))
        bars["SPY"][199]["c"] = 100
        self.assertEqual(next(decisions(days,bars)),(220,"SPY",20))

    def test_reentry_uses_open_and_unfinished_uses_close(self):
        schedule = {1:("GLD",False),2:(None,False),3:("SPY",False),4:("IEF",False)}
        bars = {"SPY":{1:dict(o=100),3:dict(o=120,c=90),4:dict(o=100,c=80)}}
        a,b = missed_moves(schedule,bars)
        self.assertEqual(a[:2],(1,3))
        self.assertAlmostEqual(a[2],20)
        self.assertIsNone(b[1])
        self.assertAlmostEqual(b[2],-20)
