from unittest import TestCase
from analysis.disclosed_trend import split, paired


class TrendTests(TestCase):
    def test_cutoff_and_tie(self):
        days = list(range(23))
        prices = {s:{0:dict(c=100),21:dict(c=c),22:dict(c=999)} for s,c in
                  (("SPY",105),("A",106),("B",105),("C",102))}
        self.assertEqual(split(days,prices,21,"ABC"),{"Ahead":["A"],"Behind or tied":["B","C"]})
        with self.assertRaises(ValueError):
            split(days,prices,20,"ABC")

    def test_shared_dates_only(self):
        history = [{"Ahead":dict(gap=a),"Behind or tied":dict(gap=b)}
                   for a,b in [(None,4),(0,-1),(4,None),(1,3)]]
        self.assertEqual(paired(history+[{}]),dict(days=2,wins=1,gap=-.5))
        self.assertIsNone(paired([])["gap"])
