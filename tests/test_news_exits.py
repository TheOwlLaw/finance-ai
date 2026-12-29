from datetime import timedelta
from unittest import TestCase
from analysis.news_exits import compare,n


class ExitTest(TestCase):
    def setUp(self):
        self.times = [n.parse_timestamp("2026-12-29T"+s+"Z") for s in ("16:54","17:24","20:50")]
        def point(t,p):
            return dict(t=(t-timedelta(seconds=1)).isoformat(),bp=p,ap=p,bs=1,**{"as":1})
        self.raw = {key:dict(COST=point(t,price),SPY=point(t,100))
                    for key,t,price in zip(("entry","short","long"),self.times,(100,99,100))}

    def test_improvement_can_still_trail(self):
        row = compare("COST",*self.times,self.raw)
        self.assertAlmostEqual(row["change"],.999/1.001)
        self.assertLess(row["long"],0)

    def test_requires_both_exits(self):
        del self.raw["long"]["COST"]
        self.assertIsNone(compare("COST",*self.times,self.raw))
        with self.assertRaises(ValueError):
            compare("COST",*reversed(self.times),self.raw)
