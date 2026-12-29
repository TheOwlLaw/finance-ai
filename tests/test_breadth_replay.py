import unittest
from analysis.breadth_replay import trials, stats, score


class Replay(unittest.TestCase):
    def setUp(self):
        self.pick = dict(rotation="DBC",filtered="SPY",benchmark="SPY")
        self.rows = [(str(i),str(i+21),self.pick,dict(SPY=1.01,DBC=.98)) for i in range(43)]

    def test_passive_cost_once(self):
        result = score([r[2:] for r in self.rows[::21]],30)
        self.assertAlmostEqual(result["SPY held"],100*(1.01**3*.997/1.003-1))
        self.assertAlmostEqual(result["benchmark"],100*((1.01*.997/1.003)**3-1))

    def test_no_partial(self):
        self.assertEqual(list(trials(self.rows[:-1],10)),[])
        self.rows[21] = ("wrong",)+self.rows[21][1:]
        with self.assertRaises(ValueError):
            list(trials(self.rows,10))

    def test_tie_is_not_a_win(self):
        result = list(trials(self.rows,10))
        self.assertEqual(len(result),1)
        self.assertEqual(stats(result)["passed"],0)
        self.assertEqual(stats(result)["strict"],0)
        self.assertGreater(result[0]["lift"],0)
        self.assertLess(result[0]["passive"],0)
