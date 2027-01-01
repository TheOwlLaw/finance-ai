from unittest import TestCase

from analysis.late_start import opportunities


class LateStartTests(TestCase):
    def test_cutoff_requires_recheck(self):
        grid = [["ok"] * 600 for _ in range(2)]
        self.assertEqual(opportunities(grid, 540, (54, 54.01)), [True, False])
        grid[1][599] = "stale"
        self.assertEqual(opportunities(grid, 540, (54, 55)), [False, False])

    def test_second_attempt_independent(self):
        grid = [["ok"] * 600 for _ in range(2)]
        grid[0][31] = "spread"
        self.assertEqual(opportunities(grid, 0, (30.2, 120)), [False, True])
        with self.assertRaises(ValueError):
            opportunities(grid, 0, (120, 30))
        with self.assertRaises(ValueError):
            opportunities(grid[:1], 0, (30, 120))
