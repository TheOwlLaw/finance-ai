import unittest
import numpy as np
from analysis.dbc_peer_move import contrast, study


class PeerMoveTests(unittest.TestCase):
    def test_signal_excludes_future_and_benchmark(self):
        moves = np.random.default_rng(11).normal(size=(65,6))
        days = [str(i) for i in range(65)]
        original, = study(days,moves)
        moves[:,1]+=10
        moves[-1,0]+=12
        changed, = study(days,moves)
        self.assertEqual(original[:2],changed[:2])
        self.assertAlmostEqual(changed[2]-original[2],2)
        moves[-2,0]-=10
        self.assertLess(next(study(days,moves))[1],original[1])

    def test_clustered_contrast(self):
        gap,se = contrast([("2026-01-01",-1,1),("2026-01-02",0,2),
                           ("2026-02-01",-2,3),("2026-02-02",0,6)])
        self.assertEqual((gap,se),(-2,1))

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            list(study(["day"]*65,np.ones((65,6))))
