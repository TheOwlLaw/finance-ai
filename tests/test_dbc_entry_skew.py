from unittest import TestCase
from analysis.dbc_entry_skew import shifts


class TimingTests(TestCase):
    def test_direction_and_same_time(self):
        prices = {"DBC":{5:1,6:1.02},"SPY":{5:1,6:1.01}}
        row, = shifts(prices,{"DBC":1.02,"SPY":1.01},range(5,7))
        for actual,expected in zip(row,(100,100,-200,-100)):
            self.assertAlmostEqual(actual,expected)

    def test_missing_minute_and_cutoff(self):
        prices = {"DBC":{5:1,7:1,8:1},"SPY":{5:1,6:1,7:1,8:1}}
        self.assertEqual(list(shifts(prices,{"DBC":1,"SPY":1},range(5,8))),[])
