import unittest
from unittest.mock import Mock

from finance_ai.providers.alpaca_data import AlpacaMarketData
from finance_ai.trial_distributions import estimate


def example():
    def fill(day, side, qty, symbol, leg):
        return dict(execution_session=day, filled_at=day+'T15:00:00Z', side=side,
                    symbol=symbol, filled_qty=qty, leg=leg)
    return dict(report=dict(comparison_status='measured', excess_return=0.01),
                marks=[dict(execution_session='2025-12-31')], plan=dict(initial_cash_each_leg=100),
                orders=[fill('2025-12-18','buy',2,'DBC','strategy'),
                        fill('2025-12-22','sell',2,'DBC','strategy'),
                        fill('2025-12-18','buy',.1,'SPY','control'),
                        fill('2025-12-19','buy',.01,'SPY','control')])


class Distributions(unittest.TestCase):
    def test_pagination_and_ex_day_trades(self):
        market = AlpacaMarketData('mock','mock')
        def page(symbol, day, rate, token):
            row = dict(symbol=symbol, id=symbol, ex_date=day, rate=rate, special=False)
            return dict(corporate_actions=dict(cash_dividends=[row]), next_page_token=token)
        market._get = Mock(side_effect=[page('DBC','2025-12-22',.74424,'next'),
                                        page('SPY','2025-12-19',1.993368,None)])
        result = estimate(example(), market)
        self.assertAlmostEqual(result['estimated_excess'], .01+(1.48848-.1993368)/100)
        self.assertIn('end=2026-03-31',market._get.call_args.args[0])
        self.assertIn('page_token=next',market._get.call_args.args[0])

    def test_unmeasured_and_unsupported(self):
        market = Mock()
        self.assertEqual(estimate({'report':{}},market)['status'],'not_measured')
        market.corporate_actions.assert_not_called()
        market.corporate_actions.return_value = [('forward_splits',dict(symbol='DBC',id='split'))]
        self.assertNotIn('estimated_excess',estimate(example(),market))
