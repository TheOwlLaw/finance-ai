import unittest

from finance_ai.evaluation import evaluate_relative_return


class RelativeEvaluationTests(unittest.TestCase):
    def test_rally_is_not_skill(self):
        score = evaluate_relative_return('LONG_CANDIDATE', 100, 102, 100, 103)
        self.assertEqual(score['result'], 'underperform')
        self.assertAlmostEqual(score['net_excess_return'], -0.011)

    def test_short_compares_with_short_benchmark(self):
        score = evaluate_relative_return('SHORT_CANDIDATE', 100, 97, 100, 99)
        self.assertAlmostEqual(score['net_excess_return'], 0.019)

    def test_costs_and_noise_band(self):
        score = evaluate_relative_return('LONG_CANDIDATE', 100, 100.1, 100, 100)
        self.assertEqual(score['result'], 'neutral')

    def test_invalid_inputs_fail(self):
        for value in (float('nan'), float('inf'), 0, -1):
            with self.assertRaises(ValueError):
                evaluate_relative_return('LONG_CANDIDATE', value, 1, 1, 1)
        with self.assertRaises(ValueError):
            evaluate_relative_return('NO_ACTION', 1, 1, 1, 1)
        with self.assertRaises(ValueError):
            evaluate_relative_return('LONG_CANDIDATE', 1, 1, 1, 1, -1)
