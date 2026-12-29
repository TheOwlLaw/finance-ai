from unittest import TestCase
from analysis.selector_sizing import size,simulate


class SizingTests(TestCase):
    def test_prior_closes_only(self):
        grid = list(range(23))
        bars = {s:{i:dict(c=100+k*(i%2)) for i in grid[:-1]}
                for s,k in (("SPY",1),("QQQ",2))}
        result = size(grid,bars,{22:("QQQ",False)},{22:22})
        self.assertAlmostEqual(result[22][1],.5,delta=.01)
        with self.assertRaises(ValueError):
            size(grid,bars,{21:("QQQ",False)},{21:21})

    def test_cash_and_fees_at_partial_weight(self):
        bars = {"QQQ":{0:dict(o=100,c=80),1:dict(o=110,c=120)}}
        marks = []
        result = simulate([0,1],bars,{0:("QQQ",.5)},10,closes=marks)
        invested = .5/1.0005
        self.assertAlmostEqual(marks[0],invested*1.8)
        self.assertAlmostEqual(marks[1],invested*2.2)
        self.assertAlmostEqual(result[0],invested*(1+1.2*.999)-1)
        self.assertEqual(result,simulate([0,1],bars,{0:("QQQ",.5)},10))

    def test_cash_exit_includes_sale_cost(self):
        marks = []
        bars = {"QQQ":{0:dict(o=100,c=100),1:dict(o=90,c=120)}}
        simulate([0,1],bars,{0:("QQQ",1),1:(None,0)},10,closes=marks)
        self.assertAlmostEqual(marks[-1],.9*.999/1.001)
