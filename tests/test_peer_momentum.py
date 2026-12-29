from unittest import TestCase
import numpy as np
from analysis.peer_momentum import scores, entries, disagreements


class PeerMomentum(TestCase):
    def setUp(self):
        self.x = np.exp(np.random.default_rng(13).normal(0,.01,(128,3)).cumsum(axis=0))

    def test_scale_and_invalid_data(self):
        a = self.x[:-1]
        np.testing.assert_allclose(scores(a), scores(a*[3,7,10]), atol=1e-10)
        with self.assertRaises(ValueError):
            scores(np.ones_like(a))
        with self.assertRaises(ValueError):
            scores(a[:-1])

    def test_prior_closes_only(self):
        names = ["SPY","DBC","GLD"]
        bars = {s:{i:{"c":v} for i,v in enumerate(x)} for s,x in zip(names,self.x.T)}
        strategy = dict(kind="momentum",symbols=names,lookback=126)
        def run():
            return dict(entries(list(range(128)),bars,strategy))
        expected = run()
        self.assertEqual(list(expected), [127])
        bars["SPY"][127]["c"] = 10000
        self.assertEqual(run(),expected)

    def test_no_overlapping_or_incomplete_holds(self):
        grid = list(range(62))
        bars = {s:{d:{"c":c,"o":100} for d in grid} for s,c in [("DBC",101),("SPY",100)]}
        picks = dict.fromkeys(grid,("DBC","DBC","SPY"))
        self.assertEqual(list(disagreements(grid,bars,picks)),[(0,.998),(21,.998)])
