from unittest import TestCase
from analysis.nvda_walk import choose, walk


class WalkTests(TestCase):
    def test_best_observation_is_removed(self):
        self.assertFalse(choose([(1,-.01)]*4+[(1,10)],1))
        self.assertFalse(choose([(1,1)]*4+[(1,None),(-1,1)],1))
        self.assertTrue(choose([(1,.1)]*5,1))
        self.assertFalse(choose([(1,.1)]*5,0))

    def test_no_current_or_future_outcome_in_decision(self):
        rows = [(str(i),1,.1) for i in range(10,30)]
        before = list(walk(rows+[("30",1,100)]))
        after = list(walk(rows+[("30",1,-100),("31",1,None)]))
        self.assertEqual(before[0][2],after[0][2])
        self.assertTrue(after[0][2]["adaptive"])
        self.assertFalse(after[1][2]["adaptive"])

    def test_rolling_window_excludes_stale_matching_day(self):
        rows = [(str(i),1 if i<15 else -1,.1) for i in range(10,31)]
        rows.append(("31",1,.1))
        self.assertFalse(list(walk(rows))[-1][2]["adaptive"])

    def test_repeated_dates_fail(self):
        with self.assertRaises(ValueError):
            list(walk([("a",1,.1)]*2))
