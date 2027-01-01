from math import log
from unittest import TestCase
from finance_ai.momentum_concentration import decompose


class ConcentrationTests(TestCase):
    def test_merged_hold_and_final_partial_interval(self):
        strategy = dict(lookback=2,rebalance_sessions=2,symbols=['A'])
        days = list(range(9))
        prices = {'A':[dict(o=100,c=c) for c in (90,90,100,100,110,120,90,150,160)],
                  'SPY':[dict(o=100,c=c) for c in (100,100,100,100,100,90,90,110,100)]}
        r = decompose(days,prices,strategy,0,10)
        self.assertEqual([(s['pick'],s['start'],s['end']) for s in r['spans']],
                         [('A',3,7),(None,7,8)])
        self.assertAlmostEqual(r['net'],log(1.5))
        self.assertAlmostEqual(r['without_best'],log(1.1))
        self.assertAlmostEqual(r['direction']['up'],log(1.25)-log(110/90))
        self.assertAlmostEqual(r['direction']['down_or_flat'],log(1.2/.9)+log(1.1))
        self.assertAlmostEqual(r['without_dbc'],r['net'])

    def test_cash_and_no_positive_contribution(self):
        strategy = dict(lookback=2,rebalance_sessions=1,symbols=['DBC'])
        prices = {'DBC':[dict(o=100,c=10)]*6,'SPY':[dict(o=100,c=i+10) for i in range(6)]}
        r = decompose(list(range(6)),prices,strategy,0,10)
        self.assertAlmostEqual(r['net'],log(13/15)+log(1.001/.999))
        self.assertEqual(r['without_best'],r['net'])
        with self.assertRaises(ValueError):
            decompose(list(range(4)),prices,strategy,0,10)
