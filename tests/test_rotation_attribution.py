import math
from unittest import TestCase
from unittest.mock import patch

from finance_ai.rotation_attribution import attribute
from finance_ai.spy_priority import priority, screen


class AttributionTests(TestCase):
    def test_overnight_gap_belongs_to_previous_position(self):
        bars = {'SPY':{'a':dict(o=100),'b':dict(o=120,c=90)}}
        run = dict(decisions=[dict(fill_session='a',target=None), dict(fill_session='b',target='SPY')],
                   end='b',final_holding='SPY',fills=[dict(quantity=1)],
                   equity_curve=[dict(equity=100),dict(equity=75/1.001)],
                   benchmark_curve=[dict(equity=100),dict(equity=90/1.001)])
        result = attribute(run,bars,10)
        self.assertAlmostEqual(result['components']['rising'],-math.log(1.2))
        self.assertEqual(result['components']['flat_or_falling'],0)
        self.assertEqual(result['components']['cost'],0)
        run['equity_curve'][-1]['equity'] = 90
        with self.assertRaisesRegex(ValueError,'reconcile'):
            attribute(run,bars,10)

    def test_cash_saves_benchmark_roundtrip(self):
        run = dict(decisions=[dict(fill_session='a',target=None)],end='a',final_holding=None,fills=[],
                   equity_curve=[dict(equity=100),dict(equity=100)],
                   benchmark_curve=[dict(equity=100),dict(equity=100/1.001)])
        result = attribute(run,{'SPY':{'a':dict(o=100,c=100)}},10)
        self.assertAlmostEqual(result['components']['cost'],math.log(1.001/.999))

    def test_preference_requires_eligibility(self):
        stats = dict(SPY=dict(score=1,eligible=True), IEF=dict(score=2,eligible=True))
        with patch('finance_ai.spy_priority.rotation_stats',return_value=stats):
            for symbol in ('SPY','IEF',None):
                self.assertEqual(priority({},dict(symbols=list(stats))),symbol)
                if symbol:
                    stats[symbol]['eligible'] = False

    def test_drawdown_alone_is_insufficient(self):
        row = dict(priority=dict(net=.1,drawdown=-.1),spy=dict(net=.2,drawdown=-.2),challenger=dict(net=.05))
        self.assertFalse(screen([row]*21)['passed'])
        row['priority']['net'] = .3
        self.assertTrue(screen([row]*21)['passed'])
