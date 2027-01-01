from unittest import TestCase
from finance_ai.form4_forward import basket, score


class Form4ForwardTests(TestCase):
    def test_cutoff_duplicates_and_issuer(self):
        row = {'Symbol':'ABC','Published UTC':'2026-12-17T21:45:00Z',
               'Screened UTC':'2026-12-17T22:20:00Z',
               'SEC':'https://www.sec.gov/Archives/edgar/data/1/000000000126000001/0000000001-26-000001-index.htm'}
        late = {**row,'Screened UTC':'2026-12-17T22:20:01Z','Symbol':'XYZ'}
        second = dict(row,SEC=row['SEC'].replace('000001-index','000002-index').replace('26000001/','26000002/'))
        self.assertEqual(basket([row,row,late,second],{'ABC':{1}}),
                         {'ABC':['000000000126000001','000000000126000002']})
        with self.assertRaises(ValueError):
            basket([row],{'ABC':{1,2}})

    def test_equal_dollars_and_stress(self):
        prices = {s:[dict(o=o,c=c)] for s,o,c in [('ABC',10,12),('XYZ',100,90),('SPY',50,51)]}
        report = score([0],prices,10)
        self.assertAlmostEqual(report['excess'],.03*.999/1.001)
        self.assertEqual(report['wins'],1)
        self.assertAlmostEqual(report['stress']['100'],1.05*.99/1.01-1.02*.999/1.001)
        self.assertLess(report['stress']['100'],report['stress']['50'])
