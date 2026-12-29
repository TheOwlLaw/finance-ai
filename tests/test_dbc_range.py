from unittest import TestCase
from analysis.dbc_range import fit, metrics, samples, scale


class RangeTests(TestCase):
    def test_only_prior_closes_determine_scale(self):
        days = list(range(43))
        bars = {s:{d:dict(o=100,c=100+(d%2 if s=="DBC" else 0)) for d in days}
                for s in ("DBC","SPY")}
        (vol,gap), = samples(days,bars)
        self.assertEqual(gap,0)
        bars["DBC"][22]["c"] = 175
        bars["DBC"][42]["c"] = 110
        (updated,actual), = samples(days,bars)
        self.assertEqual(vol,updated)
        self.assertAlmostEqual(actual,10*.999/1.001)
        with self.assertRaises(ValueError):
            scale(days[:21],bars)

    def test_empirical_quantile_and_score(self):
        self.assertEqual(fit([(2,i) for i in range(1,6)]),(4,2))
        self.assertEqual(metrics([(1,2),(1,3)],lambda x:2),(.5,4,9))
