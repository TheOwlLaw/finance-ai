from unittest import TestCase
from analysis.lead_probability import fit, probability, observations, evaluate


class LeadTests(TestCase):
    def test_constant_and_increasing(self):
        rows = [(0,"2006","DBC",i,float(i-4.5)) for i in range(10)]
        a,b = fit(rows)
        self.assertGreater(probability(a,b,9),probability(a,b,0))
        self.assertEqual(fit([(*r[:3],0,r[4]) for r in rows]),(0.,0.))
        with self.assertRaises(ValueError):
            evaluate(rows,rows,2)

    def test_prior_close_and_next_open(self):
        days = list(range(148))
        plan = dict(kind="momentum",symbols=["SPY","DBC"],lookback=126)
        bars = {s:{d:dict(o=100,c=100) for d in days} for s in plan["symbols"]}
        bars["DBC"][126]["c"] = 108
        bars["DBC"][127] = dict(o=120,c=1)
        bars["DBC"][147]["c"] = 114
        row, = observations(days,bars,plan)
        self.assertEqual(row[:3],(0,127,"DBC"))
        self.assertAlmostEqual(row[3],8)
        self.assertAlmostEqual(row[4],-5*9990/10010)
        self.assertFalse(list(observations(days[:-1],bars,plan)))
