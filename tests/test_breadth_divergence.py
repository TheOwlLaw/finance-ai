from unittest import TestCase
from analysis.breadth_divergence import signal, compare, FUNDS


class Divergence(TestCase):
    def test_strict_sign_and_information_cutoff(self):
        days = list(range(23))
        bars = {s:{d:dict(c=100) for d in days} for s in FUNDS}
        with self.assertRaises(ValueError):
            signal(bars,days,20)
        for spy,rsp,target in [(101,99,"SPY"),(101,100,"QQQ"),(99,98,"QQQ"),(102,101,"QQQ")]:
            bars["SPY"][21]["c"] = spy
            bars["RSP"][21]["c"] = rsp
            bars["RSP"][22]["c"] = 1
            self.assertEqual(signal(bars,days,21)[0],target)

    def test_no_switch_reproduces_qqq(self):
        days = [f"day{i:03}" for i in range(120)]
        prices = {s:{d:dict(o=100+i,c=101+i) for i,d in enumerate(days)} for s in FUNDS}
        for cost in (10,30):
            self.assertEqual(compare(days,prices,"day065","day120",cost),[(0,0,0)]*3)
