import unittest

from finance_ai.volume_increment import features, predict, probability, sensitivity, summarize
from finance_ai.sector_volume import SECTORS


class VolumeIncrementTests(unittest.TestCase):
    def test_constant_columns_and_one_class(self):
        self.assertAlmostEqual(probability([[1]]*4, [0,0,1,1], [1]), .5)
        self.assertAlmostEqual(probability([[1]]*4, [1]*4, [1]), 5/6)
        self.assertGreater(probability([[0],[0],[1],[1]], [0,0,1,1], [1]), .5)

    def test_only_settled_labels_and_past_inputs(self):
        raw = {s:[dict(c=100+i%7, v=100+i%3) for i in range(220)]
               for s in ['SPY', *SECTORS]}
        rows = [dict(index=50+5*i, SPY=(-1)**i) for i in range(30)]
        with self.assertRaises(ValueError):
            predict(raw, rows, 199)
        baseline = predict(raw, rows, 200)
        rows.extend([dict(index=196,SPY=1),dict(index=205,SPY=-1)])
        raw['SPY'][201]['c'] = 1e6
        self.assertEqual(baseline, predict(raw, rows, 200))
        with self.assertRaises(ValueError):
            features(raw, 48)

    def test_cash_and_paired_errors(self):
        rows = [dict(index=0, base=.5, price=.75, volume=.25, SPY=.02),
                dict(index=1, base=.5, price=.25, volume=.75, SPY=-.04)]
        result = summarize(rows)
        self.assertEqual(result['price'], dict(brier=.0625, invested=1, mean_pct=1.0))
        self.assertEqual(result['volume']['mean_pct'], -2.)
        self.assertEqual(sensitivity(['2024','2025'],rows), (.5,.5))
