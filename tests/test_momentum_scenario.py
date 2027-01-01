from unittest import TestCase
from finance_ai.momentum_scenario import project


class ScenarioTests(TestCase):
    def test_flat_and_threshold(self):
        hurdles = {"A": .10, "B": -.10}
        winner, scores, levels = project(hurdles, {})
        self.assertEqual(winner, "B")
        self.assertAlmostEqual(levels["A"], 1.1/.9-1)
        self.assertAlmostEqual(levels["B"], -.1)
        self.assertEqual(project(hurdles, {"A":levels["A"]+.001})[0], "A")
        self.assertEqual(project(hurdles, {"B":-.1})[0], None)

    def test_tie_and_invalid(self):
        self.assertEqual(project({"B":0, "A":0}, {"A":.1, "B":.1})[0], "A")
        for moves in ({"C":0}, {"A":float("nan")}, {"A":-1}):
            with self.assertRaises(ValueError):
                project({"A":0}, moves)
