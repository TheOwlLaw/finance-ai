import unittest
from analysis.trend_rotation import periods, pick, drawdown


class TrendRotation(unittest.TestCase):
    def setUp(self):
        self.days = [f"{i:010d}" for i in range(222)]
        self.strategy = dict(kind="momentum",lookback=126,symbols=["SPY","DBC"])
        self.bars = {s:{d:dict(o=10,c=10) for d in self.days} for s in self.strategy["symbols"]}
        self.bars["DBC"][self.days[199]]["c"] = 15

    def test_no_entry_close(self):
        self.bars["SPY"][self.days[200]]["c"] = 100
        self.bars["DBC"][self.days[221]]["o"] = 12
        row, = periods(self.days,self.bars,self.strategy)
        self.assertEqual(row[2]["filtered"],"DBC")
        self.assertAlmostEqual(row[3]["DBC"],1.2)

    def test_above_average(self):
        self.bars["SPY"][self.days[199]]["c"] = 11
        self.assertEqual(pick(self.days[:200],self.bars,self.strategy)["filtered"],"SPY")

    def test_invalid_window(self):
        with self.assertRaises(ValueError):
            pick(self.days[:199],self.bars,self.strategy)

    def test_daily_loss_before_recovery(self):
        self.bars["DBC"][self.days[201]]["c"] = 8
        block = list(periods(self.days,self.bars,self.strategy))
        dd,ret = drawdown(block,self.days,self.bars,"filtered",0)
        self.assertAlmostEqual(dd,-20)
        self.assertAlmostEqual(ret,0)
