from unittest import TestCase
from analysis.relative_persistence import strength, replay, stats


class Persistence(TestCase):
    def test_remove_five_relative_moves(self):
        spy = [2.**i for i in range(127)]
        stock = [v*1.01**min(i,5) for i,v in enumerate(spy)]
        whole,left = strength(stock,spy)
        self.assertAlmostEqual(whole,100*(1.01**5-1))
        self.assertAlmostEqual(left,0)
        with self.assertRaises(ValueError):
            strength(stock[:-1],spy)

    def test_entry_price_cannot_change_selection(self):
        days = list(range(148))
        strategy = dict(kind="momentum",lookback=126,symbols=["DBC","SPY"])
        bars = {s:{d:dict(o=100,c=100) for d in days} for s in strategy["symbols"]}
        bars["DBC"][126]["c"] = 110
        bars["DBC"][127] = dict(o=90,c=50)
        rows = replay(days,bars,strategy)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0][1],"DBC")
        self.assertAlmostEqual(rows[0][3],100*(100/90-1)*.999/1.001)

    def test_cash_preserved_and_concentrated_pick_replaced(self):
        rows = [(1,None,0,2)]*21+[(2,"DBC",-1,-1)]*21
        self.assertEqual(list(stats(rows)),[(.5,1,.5,1)]*21)
