from unittest import TestCase
from analysis.trial_feedback import gate


class TrialFeedbackTests(TestCase):
    def test_decision_day_never_enters_history(self):
        grid = list(range(64))
        bars = {s:{i:dict(o=100,c=100) for i in grid} for s in ("DBC","SPY")}
        picks = {i:("DBC",False) for i in (0,21,42)}
        bars["DBC"][62]["c"] = 110
        expected = .1*.999/1.001
        self.assertAlmostEqual(gate(grid,bars,picks,63,10),expected)
        bars["DBC"][63]["c"] = 1
        self.assertAlmostEqual(gate(grid,bars,picks,63,10),expected)
        with self.assertRaises(ValueError):
            gate(grid,bars,picks,62,10)

    def test_charge_switches(self):
        grid = list(range(63))
        bars = {s:{i:dict(o=100,c=100) for i in grid} for s in ("DBC","SPY")}
        picks = {0:("DBC",False),21:("SPY",False),42:("DBC",False)}
        self.assertLess(gate(grid,bars,picks,63,10),0)
        self.assertEqual(gate(grid,bars,picks,63,0),0)
