from unittest import TestCase
from analysis.relative_payoffs import STEP, gap, walk


class PayoffTests(TestCase):
    def test_uses_only_matured_returns(self):
        outcomes = [10.] + [-20.]*STEP
        rows = list(walk([-2.,2.],outcomes,[(.75,.5)]*len(outcomes)))
        self.assertEqual(rows[STEP-1][:2],((1.,0.),0.))
        self.assertEqual(rows[STEP][0],(4.,2.))
        self.assertAlmostEqual(rows[STEP][1],10/3)

    def test_cost_and_endpoints(self):
        days = list(range(STEP+1))
        bars = {s:{d:dict(o=100,c=100) for d in days} for s in ("QQQ","SPY")}
        bars["QQQ"][0]["o"] = 50
        bars["QQQ"][STEP]["c"] = 101
        self.assertAlmostEqual(gap(days,bars,1),9990/10010)
        with self.assertRaises(ValueError):
            gap(days,bars,2)
