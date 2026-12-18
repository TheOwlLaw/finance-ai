"""Fixed-rule historical research with explicit selection and retained failures."""
from __future__ import annotations

from datetime import date
import hashlib
import json
import math
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

from .backtest import performance_metrics
from .timeutils import parse_timestamp, utc_now

NY = ZoneInfo('America/New_York')
ENGINE_VERSION = 'prior-close-next-open-v1'


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def normalize_bars(dataset: dict, symbols: list[str], benchmark: str) -> tuple[list[str], dict]:
    normalized = {}
    for symbol in symbols:
        rows = {}
        for bar in dataset.get(symbol, []):
            stamp = parse_timestamp(bar.get('t'))
            if stamp is None:
                raise ValueError(f'{symbol}: missing bar timestamp')
            day = stamp.astimezone(NY).date().isoformat()
            values = {key: float(bar[key]) for key in ('o', 'h', 'l', 'c')}
            if any(not math.isfinite(value) or value <= 0 for value in values.values()):
                raise ValueError(f'{symbol} {day}: prices must be finite and positive')
            if values['l'] > min(values['o'], values['c']) or values['h'] < max(values['o'], values['c']):
                raise ValueError(f'{symbol} {day}: invalid OHLC ordering')
            if day in rows:
                raise ValueError(f'{symbol} {day}: duplicate daily bar')
            rows[day] = values
        if not rows:
            raise ValueError(f'{symbol}: no historical bars')
        normalized[symbol] = rows
    sessions = sorted(normalized[benchmark])
    missing = {symbol: [day for day in sessions if day not in rows] for symbol, rows in normalized.items()}
    missing = {symbol: days for symbol, days in missing.items() if days}
    if missing:
        raise ValueError('Incomplete daily coverage: ' + json.dumps({k: {'count': len(v), 'first': v[:3]} for k,v in missing.items()}))
    return sessions, normalized


def choose_target(history: dict[str, list[float]], strategy: dict) -> str | None:
    lookback = strategy['lookback']
    if not isinstance(lookback, int) or lookback < 2:
        raise ValueError('lookback must be an integer >=2')
    symbols = strategy['symbols']
    if strategy['kind'] == 'trend':
        if len(symbols) != 1:
            raise ValueError('trend requires exactly one security')
        prices = history[symbols[0]]
        if len(prices) < lookback:
            return None
        return symbols[0] if prices[-1] > mean(prices[-lookback:]) else None
    if strategy['kind'] != 'momentum':
        raise ValueError('unsupported strategy kind')
    scores = []
    for symbol in symbols:
        prices = history[symbol]
        if len(prices) < lookback + 1:
            return None
        scores.append((prices[-1] / prices[-lookback-1] - 1, symbol))
    # Stable alphabetical tie break, declared before any market returns are read.
    score, symbol = sorted(scores, key=lambda item: (-item[0], item[1]))[0]
    return symbol if score > 0 else None


def simulate(sessions: list[str], bars: dict, strategy: dict, start: str, end: str,
             benchmark: str, starting_cash: float, cost_bps: float, *, offset: int = 0, selector=choose_target) -> dict:
    if not math.isfinite(cost_bps) or not 0 <= cost_bps < 10000:
        raise ValueError('cost_bps must be finite and between 0 and 10000')
    if not math.isfinite(starting_cash) or starting_cash <= 0:
        raise ValueError('starting cash must be finite and positive')
    if strategy['rebalance_sessions'] < 1:
        raise ValueError('rebalance interval must be positive')
    if type(offset) is not int or not 0 <= offset < strategy['rebalance_sessions']:
        raise ValueError('Invalid rotation offset')
    days = [day for day in sessions if start <= day <= end]
    if not days:
        raise ValueError(f'no sessions in {start}..{end}')
    history = {symbol: [bars[symbol][day]['c'] for day in sessions if day < days[0]] for symbol in bars}
    if any(len(history[symbol]) < strategy['lookback'] + 1 for symbol in strategy['symbols']):
        raise ValueError('insufficient pre-period warmup')
    rate = cost_bps / 10000
    cash, quantity, holding = float(starting_cash), 0.0, None
    benchmark_quantity = starting_cash / (bars[benchmark][days[0]]['o'] * (1 + rate))
    fills, decisions = [], []
    curve = [{'observed_at': days[0] + ' pre-open', 'equity': starting_cash}]
    benchmark_curve = [{'observed_at': days[0] + ' pre-open', 'equity': starting_cash}]
    annual = {}
    for index, day in enumerate(days):
        if index == 0 or index % strategy['rebalance_sessions'] == offset:
            target = selector(history, strategy)
            decision_day = max(value for value in sessions if value < day)
            decisions.append({'decision_session': decision_day, 'fill_session': day, 'target': target})
            if target != holding:
                if holding is not None:
                    price = bars[holding][day]['o'] * (1-rate)
                    cash += quantity * price
                    fills.append({'symbol': holding, 'quantity': -quantity, 'price': price,
                                  'decision_session': decision_day, 'fill_session': day})
                quantity = 0.0
                if target is not None:
                    price = bars[target][day]['o'] * (1+rate)
                    quantity = cash / price
                    fills.append({'symbol': target, 'quantity': quantity, 'price': price,
                                  'decision_session': decision_day, 'fill_session': day})
                    cash = 0.0
                holding = target
        value = cash + (quantity * bars[holding][day]['c'] if holding else 0.0)
        benchmark_value = benchmark_quantity * bars[benchmark][day]['c']
        year = day[:4]
        if year not in annual:
            annual[year] = {'account_start': curve[-1]['equity'], 'benchmark_start': benchmark_curve[-1]['equity']}
        annual[year].update(account_end=value, benchmark_end=benchmark_value)
        curve.append({'observed_at': day, 'equity': value})
        benchmark_curve.append({'observed_at': day, 'equity': benchmark_value})
        for symbol in bars:
            history[symbol].append(bars[symbol][day]['c'])
    account_metrics = performance_metrics(curve, fills)
    benchmark_metrics = performance_metrics(benchmark_curve)
    yearly = {year: {'account_return': values['account_end']/values['account_start']-1,
                     'benchmark_return': values['benchmark_end']/values['benchmark_start']-1,
                     'excess_return': values['account_end']/values['account_start'] -
                                      values['benchmark_end']/values['benchmark_start']}
              for year, values in annual.items()}
    return {'strategy': strategy['name'], 'start': days[0], 'end': days[-1], 'sessions': len(days),
            'one_way_cost_bps': cost_bps, 'performance': account_metrics, 'benchmark_performance': benchmark_metrics,
            'excess_return': account_metrics['total_return'] - benchmark_metrics['total_return'],
            'yearly': yearly, 'decisions': decisions, 'fills': fills, 'equity_curve': curve,
            'benchmark_curve': benchmark_curve, 'final_holding': holding}


def eligible(result: dict, selection: dict) -> bool:
    return not rejection_reasons(result, selection)


def rejection_reasons(result: dict, selection: dict) -> list[str]:
    reasons = []
    if result['sessions'] < selection['minimum_sessions']:
        reasons.append('insufficient evaluation sessions')
    if result['excess_return'] <= 0:
        reasons.append('net return did not beat benchmark')
    if result['performance']['max_drawdown'] < result['benchmark_performance']['max_drawdown']:
        reasons.append('maximum drawdown worse than benchmark')
    if sum(year['excess_return'] > 0 for year in result['yearly'].values()) < selection['minimum_positive_excess_years']:
        reasons.append('too few calendar years with positive excess return')
    return reasons


def validate_plan(plan: dict) -> None:
    symbols = plan['symbols']
    if not symbols or len(set(symbols)) != len(symbols) or plan['benchmark'] not in symbols:
        raise ValueError('invalid research universe')
    if plan['cash_yield'] != 0:
        raise ValueError('this engine supports zero cash yield only')
    selection = plan['selection']
    if (selection['rank_eligible_by'] != 'validation_excess_return'
            or not selection['require_positive_excess_return']
            or not selection['require_drawdown_no_worse_than_benchmark']
            or not selection['holdout_require_positive_excess_at_base_and_stress_cost']):
        raise ValueError('unsupported selection policy')
    if selection['minimum_sessions'] < 1 or selection['minimum_positive_excess_years'] < 1:
        raise ValueError('minimum evidence thresholds must be positive')
    if plan['one_way_cost_bps'] < 0 or plan['stress_one_way_cost_bps'] < plan['one_way_cost_bps']:
        raise ValueError('stress costs must be at least base costs')
    previous_end = plan['data_start']
    for name in ('development', 'validation', 'historical_holdout'):
        start, end = plan['periods'][name]
        date.fromisoformat(start); date.fromisoformat(end)
        if not previous_end < start <= end < plan['data_end_exclusive']:
            raise ValueError('periods must be disjoint, ordered, and inside the data request')
        previous_end = end
    names = [s['name'] for s in plan['strategies']]
    if len(set(names)) != len(names) or not names:
        raise ValueError('strategy names must be nonempty and unique')
    for strategy in plan['strategies']:
        if not set(strategy['symbols']) <= set(symbols) or not strategy['symbols']:
            raise ValueError('strategy has unknown securities')


def run_experiment(plan: dict, dataset: dict) -> dict:
    validate_plan(plan)
    sessions, bars = normalize_bars(dataset, plan['symbols'], plan['benchmark'])
    if sessions[0] > plan['data_start'] and sessions[0] > plan['periods']['development'][0]:
        raise ValueError('data begins after first evaluation period')
    strategies = plan['strategies']
    results = {}
    for period, (start, end) in plan['periods'].items():
        results[period] = {strategy['name']: simulate(sessions, bars, strategy, start, end, plan['benchmark'],
                                                     plan['starting_cash'], plan['one_way_cost_bps'])
                           for strategy in strategies}
        for result in results[period].values():
            if (date.fromisoformat(result['start']) - date.fromisoformat(start)).days > 7 or \
                    (date.fromisoformat(end) - date.fromisoformat(result['end'])).days > 7:
                raise ValueError(f'{period}: source coverage does not reach period boundaries')
    candidates = [strategy['name'] for strategy in strategies if eligible(results['validation'][strategy['name']], plan['selection'])]
    candidates.sort(key=lambda name: (-results['validation'][name]['excess_return'], name))
    selected = candidates[0] if candidates else None
    stress = None
    passed = False
    if selected:
        strategy = next(item for item in strategies if item['name'] == selected)
        start, end = plan['periods']['historical_holdout']
        stress = simulate(sessions, bars, strategy, start, end, plan['benchmark'],
                          plan['starting_cash'], plan['stress_one_way_cost_bps'])
        holdout = results['historical_holdout'][selected]
        passed = eligible(holdout, plan['selection']) and stress['excess_return'] > 0
    return {'engine_version': ENGINE_VERSION, 'experiment_id': plan['experiment_id'],
            'plan_hash': digest(plan), 'dataset_hash': digest(dataset), 'results': results,
            'validation_eligible': candidates, 'validation_selected': selected, 'holdout_cost_stress': stress,
            'validation_rejections': {name: rejection_reasons(value, plan['selection'])
                                      for name,value in results['validation'].items()},
            'paper_candidate': selected if passed else None,
            'decision': 'eligible_for_prospective_paper_experiment' if passed else 'no_strategy_passed',
            'limitations': plan['limitations']}


def report_markdown(result: dict, feed: str) -> str:
    lines = ['# Fixed-rule ETF research experiment', '', f"Decision: **{result['decision']}**.", '',
             f"Validation-selected strategy: {result['validation_selected'] or 'none'}. Feed: {feed}.", '',
             '| Period | Strategy | Net return | SPY return | Excess (pp) | Drawdown | SPY drawdown |',
             '|---|---|---:|---:|---:|---:|---:|']
    for period, items in result['results'].items():
        for name, value in items.items():
            p, b = value['performance'], value['benchmark_performance']
            lines.append(f"| {period} | {name} | {p['total_return']:.2%} | {b['total_return']:.2%} | "
                         f"{value['excess_return']*100:+.2f} | {p['max_drawdown']:.2%} | {b['max_drawdown']:.2%} |")
    if result['holdout_cost_stress']:
        stress = result['holdout_cost_stress']
        lines += ['', f"Selected holdout at {stress['one_way_cost_bps']} bps one-way costs: "
                      f"{stress['performance']['total_return']:.2%} versus SPY {stress['benchmark_performance']['total_return']:.2%}."]
    lines += ['', '## Validation rejection reasons', '']
    for name, reasons in result['validation_rejections'].items():
        lines.append(f"- {name}: {', '.join(reasons) if reasons else 'passed validation criteria'}.")
    lines += ['', '## Interpretation limits', ''] + ['- ' + text for text in result['limitations']]
    lines += ['', f"Plan SHA-256: `{result['plan_hash']}`.", f"Dataset SHA-256: `{result['dataset_hash']}`.", '']
    return '\n'.join(lines)


def execute_experiment(plan_path: Path, output_dir: Path, market_data) -> dict:
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    validate_plan(plan)
    output_dir.mkdir(parents=True, exist_ok=True)
    plan_hash = digest(plan)
    declaration = output_dir / 'declaration.json'
    if declaration.exists():
        if json.loads(declaration.read_text(encoding='utf-8'))['plan_hash'] != plan_hash:
            raise ValueError('output directory belongs to a different declared plan')
    else:
        declaration.write_text(json.dumps({'declared_at': utc_now().isoformat(), 'plan_hash': plan_hash,
                                          'engine_version': ENGINE_VERSION, 'plan': plan}, indent=2), encoding='utf-8')
    data_path = output_dir / 'dataset.json'
    if data_path.exists():
        envelope = json.loads(data_path.read_text(encoding='utf-8'))
        if envelope['feed'] != market_data.feed or envelope['plan_hash'] != plan_hash:
            raise ValueError('cached dataset policy mismatch')
        dataset = envelope['bars']
        if envelope['dataset_hash'] != digest(dataset):
            raise ValueError('cached dataset hash mismatch')
    else:
        dataset = {}
        for symbol in plan['symbols']:
            dataset[symbol] = market_data.daily_bars(symbol, plan['data_start'], plan['data_end_exclusive'])
        envelope = {'captured_at': utc_now().isoformat(), 'feed': market_data.feed, 'adjustment': 'all',
                    'plan_hash': plan_hash, 'dataset_hash': digest(dataset), 'bars': dataset}
        data_path.write_text(json.dumps(envelope, sort_keys=True, allow_nan=False), encoding='utf-8')
    result = run_experiment(plan, dataset)
    source = Path(__file__).read_bytes()
    source_hash = hashlib.sha256(source).hexdigest()
    result.update(feed=market_data.feed, completed_at=utc_now().isoformat(), engine_source_hash=source_hash)
    (output_dir / f'engine-{source_hash[:12]}.py').write_bytes(source)
    (output_dir / f'result-{digest(result)[:16]}.json').write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    (output_dir / 'results.json').write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    (output_dir / 'report.md').write_text(report_markdown(result, market_data.feed), encoding='utf-8')
    return {key: result[key] for key in ('decision', 'validation_selected', 'paper_candidate', 'plan_hash', 'dataset_hash')}
