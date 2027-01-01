from unittest import TestCase
from analysis.trio_comparison import hold, TRIO, blocks


class TrioTests(TestCase):
    def test_equal_initial_dollars_no_rebalancing(self):
        bars = {s:{0:dict(o=100,c=100),1:dict(o=100,c=100)} for s in TRIO}
        bars["QQQ"][0]["c"] = 200
        bars["QQQ"][1] = dict(o=200,c=150)
        net, dd = hold([0,1],bars,TRIO,10)
        self.assertAlmostEqual(net,(3.5/3)*.999/1.001-1)
        self.assertAlmostEqual(dd,3.5/4*.999-1)
        with self.assertRaises(ValueError):
            hold([0,1],bars,["SPY","SPY"],10)

    def test_disjoint_and_complete(self):
        bars = {s:{i:dict(o=100,c=100) for i in range(5)} for s in TRIO}
        self.assertEqual([d for d,_ in blocks(list(range(5)),bars,2)],[0,2])
