from unittest import TestCase
from analysis.trial_cohorts import stress, spaced


class CohortChecks(TestCase):
    def test_remove_only_one_extreme(self):
        n,win,avg,typical,lower,upper = stress([2,2,-4,0])
        self.assertEqual((n,win,avg,typical),(4,.5,0,1))
        self.assertAlmostEqual(lower,-2/3)
        self.assertAlmostEqual(upper,4/3)
        with self.assertRaises(ValueError):
            stress([1,2])

    def test_first_available_entry_after_complete_hold(self):
        rows = [(i,"DBC" if i in (0,1,62,63,64,125,129) else "SPY",i) for i in range(130)]
        self.assertEqual(list(spaced(rows,0)),[0,63,129])
        self.assertEqual(list(spaced(rows,1)),[1,64,129])
