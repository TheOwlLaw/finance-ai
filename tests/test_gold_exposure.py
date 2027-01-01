from unittest import TestCase
from finance_ai.gold_exposure import compare, initial_weight


class GoldExposureTests(TestCase):
    def test_drift_and_endpoints(self):
        ratios = [1,4]
        self.assertAlmostEqual(initial_weight(ratios,.5),1/3)
        self.assertEqual(initial_weight(ratios,0),0)
        self.assertEqual(initial_weight(ratios,1),1)

    def test_actual_open_positions_and_fees(self):
        bars = {'SPY':{'a':dict(o=100),'b':dict(o=100,c=110)},
                'GLD':{'a':dict(o=100),'b':dict(o=400,c=200)}}
        fee = .999/1.001
        # Gold sold at second open. SPY bought there and liquidated at close.
        run = dict(decisions=[dict(fill_session='a',target='GLD'),dict(fill_session='b',target='SPY')],
                   end='b',final_holding='SPY',equity_curve=[dict(equity=100),
                   dict(equity=440*fee/1.001)])
        result = compare(run,['a','b'],bars,10)
        self.assertEqual(result['exposure'],.5)
        self.assertAlmostEqual(result['initial'],1/3)
        self.assertAlmostEqual(result['passive'],1.4*fee-1)
        self.assertAlmostEqual(result['gold_timing'],4.4*fee**2-1)
        self.assertAlmostEqual(result['overnight'],result['gold_timing'])
        run['equity_curve'][-1]['equity'] = 400
        with self.assertRaises(ValueError):
            compare(run,['a','b'],bars,10)
