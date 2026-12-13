from copy import deepcopy
from datetime import date, timedelta
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from finance_ai.strategy_experiment import (
    choose_target, normalize_bars, simulate, rejection_reasons, run_experiment,
    execute_experiment, validate_plan,
)


def bar(day, open_price, close=None):
    close = open_price if close is None else close
    return {'t': day+'T05:00:00Z', 'o': open_price, 'c': close,
            'h': max(open_price, close), 'l': min(open_price, close)}


def fixture():
    days = [(date(2026, 1, 1)+timedelta(days=i)).isoformat() for i in range(9)]
    dataset = {'SPY': [bar(d, p) for d,p in zip(days, (80, 90, 100, 120, 120, 120, 120, 120, 120))],
               'GLD': [bar(d, 100) for d in days]}
    sessions, bars = normalize_bars(dataset, ['SPY','GLD'], 'SPY')
    strategy = {'name': 'test_trend', 'kind': 'trend', 'symbols':['SPY'], 'lookback':2, 'rebalance_sessions':1}
    return days, sessions, bars, strategy


class StrategyExperimentTests(unittest.TestCase):
    def test_same_day_close_does_not_change_that_days_open_decision(self):
        days, sessions, bars, strategy = fixture()
        original = simulate(sessions,bars,strategy,days[3],days[4],'SPY',10000,0)
        poisoned = deepcopy(bars)
        poisoned['SPY'][days[3]]['c'] = 1
        changed = simulate(sessions,poisoned,strategy,days[3],days[4],'SPY',10000,0)
        self.assertEqual(original['decisions'][0], changed['decisions'][0])
        self.assertEqual(original['fills'][0], changed['fills'][0])
        self.assertNotEqual(original['decisions'][1]['target'], changed['decisions'][1]['target'])

    def test_gapped_next_open_uses_actual_cash_not_future_close(self):
        days,sessions,bars,strategy = fixture()
        bars['SPY'][days[3]]['o'] = 200
        bars['SPY'][days[3]]['c'] = 220
        result = simulate(sessions,bars,strategy,days[3],days[3],'SPY',10000,0)
        self.assertEqual(result['fills'][0]['quantity'],50)
        self.assertEqual(result['equity_curve'][-1]['equity'],11000)
        self.assertEqual(result['equity_curve'][0]['equity'],10000)
        self.assertEqual(result['excess_return'],0)

    def test_future_data_cannot_change_prefix(self):
        days,sessions,bars,strategy = fixture()
        original = simulate(sessions,bars,strategy,days[3],days[4],'SPY',10000,5)
        poisoned = deepcopy(bars)
        for day in days[5:]:
            poisoned['SPY'][day] = {'o':1, 'h':1000000, 'l':1, 'c':1000000}
        full = simulate(sessions,poisoned,strategy,days[3],days[-1],'SPY',10000,5)
        self.assertEqual(original['equity_curve'],full['equity_curve'][:3])
        self.assertEqual(original['fills'], [f for f in full['fills'] if f['fill_session']<=days[4]])

    def test_costs_on_entry_and_exit_without_churn_in_same_holding(self):
        days,sessions,bars,strategy = fixture()
        bars['SPY'][days[3]]['c'] = 1
        result = simulate(sessions,bars,strategy,days[3],days[4],'SPY',10000,100)
        quantity = 10000/(120*1.01)
        self.assertAlmostEqual(result['fills'][0]['quantity'],quantity)
        self.assertAlmostEqual(result['equity_curve'][-1]['equity'],quantity*120*.99)
        self.assertEqual(len(result['fills']),2)
        self.assertIsNone(result['final_holding'])
        normal = simulate(sessions,fixture()[2],strategy,days[3],days[4],'SPY',10000,100)
        self.assertEqual(len(normal['fills']),1)
        self.assertEqual(normal['excess_return'],0)

    def test_no_positive_momentum_remains_cash(self):
        strategy={'kind':'momentum','symbols':['SPY','GLD'],'lookback':2}
        self.assertIsNone(choose_target({'SPY':[3,2,1],'GLD':[2,2,2]},strategy))
        self.assertEqual(choose_target({'SPY':[1,2,3],'GLD':[1,2,3]},strategy),'GLD')

    def test_missing_duplicate_invalid_bars_are_rejected(self):
        dataset={'SPY':[bar('2026-01-01',100)],'GLD':[bar('2026-01-02',100)]}
        with self.assertRaisesRegex(ValueError,'Incomplete daily coverage'):
            normalize_bars(dataset,['SPY','GLD'],'SPY')
        with self.assertRaisesRegex(ValueError,'duplicate'):
            normalize_bars({'SPY':[bar('2026-01-01',100)]*2},['SPY'],'SPY')
        bad = bar('2026-01-01',100)
        bad['c']=float('nan')
        with self.assertRaises(ValueError):
            normalize_bars({'SPY':[bad]},['SPY'],'SPY')

    def test_warmup_and_starting_cash_are_enforced(self):
        days,sessions,bars,strategy=fixture()
        with self.assertRaisesRegex(ValueError,'warmup'):
            simulate(sessions,bars,strategy,days[1],days[3],'SPY',10000,5)
        for cost in (-1,float('nan'),10000):
            with self.assertRaises(ValueError):
                simulate(sessions,bars,strategy,days[3],days[4],'SPY',10000,cost)

    def test_selection_uses_validation_not_holdout_winner(self):
        plan_path=Path(__file__).resolve().parents[1]/'config'/'strategy_experiment_v1.json'
        plan=json.loads(plan_path.read_text())
        plan['selection']['minimum_sessions']=1
        plan['selection']['minimum_positive_excess_years']=1
        names=[s['name'] for s in plan['strategies']]
        def fake_sim(sessions,bars,strategy,start,end,benchmark,cash,cost):
            # First candidate wins validation, second wins holdout. The result
            # must retain the first selection even though it fails holdout.
            good = (start==plan['periods']['validation'][0] and strategy['name']==names[0]) or \
                   (start==plan['periods']['historical_holdout'][0] and strategy['name']==names[1])
            return {'strategy':strategy['name'],'sessions':700,'start':start,'end':end,
                    'excess_return':.1 if good else -.1,
                    'performance':{'max_drawdown':-.1},'benchmark_performance':{'max_drawdown':-.2},
                    'yearly':{'2025':{'excess_return':.1 if good else -.1}}}
        with patch('finance_ai.strategy_experiment.normalize_bars',return_value=(['2016-01-04'],{})), \
             patch('finance_ai.strategy_experiment.simulate',side_effect=fake_sim):
            result=run_experiment(plan,{})
        self.assertEqual(result['validation_selected'],names[0])
        self.assertIsNone(result['paper_candidate'])
        self.assertEqual(result['decision'],'no_strategy_passed')

    def test_gate_does_not_accept_aggregate_profit_without_consistency(self):
        value={'sessions':700,'excess_return':.2,'performance':{'max_drawdown':-.1},
               'benchmark_performance':{'max_drawdown':-.2},
               'yearly':{'2021':{'excess_return':-.1},'2022':{'excess_return':.5},'2023':{'excess_return':-.1}}}
        reasons=rejection_reasons(value,{'minimum_sessions':504,'minimum_positive_excess_years':2})
        self.assertEqual(reasons,['too few calendar years with positive excess return'])

    def test_cached_dataset_and_declaration_are_verified(self):
        plan_path=Path(__file__).resolve().parents[1]/'config'/'strategy_experiment_v1.json'
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory)
            market=Mock(feed='sip')
            with patch('finance_ai.strategy_experiment.run_experiment',side_effect=ValueError('stop after capture')):
                market.daily_bars.return_value=[]
                with self.assertRaisesRegex(ValueError,'stop after capture'):
                    execute_experiment(plan_path,output,market)
            envelope=json.loads((output/'dataset.json').read_text())
            envelope['bars']['SPY']=[bar('2026-01-01',100)]
            (output/'dataset.json').write_text(json.dumps(envelope))
            market.reset_mock()
            with self.assertRaisesRegex(ValueError,'hash mismatch'):
                execute_experiment(plan_path,output,market)
            market.daily_bars.assert_not_called()
            declaration=json.loads((output/'declaration.json').read_text())
            declaration['plan_hash']='changed'
            (output/'declaration.json').write_text(json.dumps(declaration))
            with self.assertRaisesRegex(ValueError,'different declared plan'):
                execute_experiment(plan_path,output,market)

    def test_overlapping_periods_are_rejected_before_network(self):
        plan=json.loads((Path(__file__).resolve().parents[1]/'config'/'strategy_experiment_v1.json').read_text())
        plan['periods']['historical_holdout'][0]='2022-01-01'
        with self.assertRaisesRegex(ValueError,'disjoint'):
            validate_plan(plan)


if __name__=='__main__':
    unittest.main()
