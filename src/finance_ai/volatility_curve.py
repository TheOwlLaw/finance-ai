"""Research-only VIX curve overlay with delayed signals and open execution."""
from __future__ import annotations

import argparse
import csv
from datetime import date
import hashlib
import io
import json
import math
from pathlib import Path

from .backtest import performance_metrics
from .config import Settings
from .guidance_experiment import cache_calendar, cache_prices
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .providers.feeds import fetch_bytes
from .strategy_experiment import digest
from .timeutils import utc_now


def load_series(directory, name, user_agent, start, end):
    path = directory / f'{name}.csv'
    manifest = directory / f'{name}-source.json'
    url = f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={name}&cosd={start}&coed={end}'
    if path.exists():
        raw = path.read_bytes()
        source = json.loads(manifest.read_text(encoding='utf-8'))
        if source['url'] != url or source['sha256'] != hashlib.sha256(raw).hexdigest():
            raise ValueError(f'Cached series {name} failed provenance checks')
    else:
        raw = fetch_bytes(url, user_agent, accept='text/csv')
        source = {'url': url, 'sha256': hashlib.sha256(raw).hexdigest(), 'captured_at': utc_now().isoformat()}
    reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if reader.fieldnames != ['observation_date', name]:
        raise ValueError(f'Unexpected CSV schema for {name}')
    values = {}
    for row in reader:
        day = date.fromisoformat(row['observation_date']).isoformat()
        if row[name] in ('', '.'):
            continue
        value = float(row[name])
        if not math.isfinite(value) or value <= 0 or day in values:
            raise ValueError(f'Invalid volatility observation for {day}: {name}')
        values[day] = value
    if not path.exists():
        path.write_bytes(raw)
        manifest.write_text(json.dumps(source, indent=2), encoding='utf-8')
    return values, source


def simulate(sessions, prices, short, long, bounds, lag, cost_bps):
    if lag < 2 or not 0 <= cost_bps < 10000:
        raise ValueError('Invalid signal lag or transaction cost')
    def position(index, day):
        if index < lag or sessions[index - lag] not in short or sessions[index - lag] not in long:
            raise ValueError(f'Missing delayed volatility observation for {day}')
        signal_day = sessions[index - lag]
        return short[signal_day] > long[signal_day], signal_day
    return simulate_open_cash(sessions, prices, bounds, cost_bps, position)


def simulate_open_cash(sessions, prices, bounds, cost_bps, position):
    """Run the SPY/cash accounting over a rule that supplies risk and evidence date."""
    if not 0 <= cost_bps < 10000:
        raise ValueError('Invalid transaction cost')
    rate = cost_bps / 10000
    low, high = bounds
    evaluations = [(index, day) for index, day in enumerate(sessions) if low <= day <= high]
    if not evaluations:
        raise ValueError('No trading sessions in evaluation period')
    first = evaluations[0][1]
    cash, shares, passive_shares = 100000.0, 0.0, 100000.0 / prices[first]['o']
    seed = {'observed_at': first + ' pre-open', 'equity': cash}
    curve, benchmark, fills = [seed.copy()], [seed.copy()], []
    flat_sessions = 0
    for index, day in evaluations:
        risk_off, signal_day = position(index, day)
        opening = prices[day]['o']
        if risk_off:
            flat_sessions += 1
            if shares:
                cash = shares * opening * (1 - rate)
                fills.append({'session': day, 'signal_session': signal_day, 'side': 'sell',
                              'symbol': 'SPY', 'quantity': shares, 'price': opening})
                shares = 0.0
        elif not shares:
            shares = cash / (opening * (1 + rate))
            cash = 0.0
            fills.append({'session': day, 'signal_session': signal_day, 'side': 'buy',
                          'symbol': 'SPY', 'quantity': shares, 'price': opening})
        curve.append({'observed_at': day, 'equity': cash + shares * prices[day]['c']})
        benchmark.append({'observed_at': day, 'equity': passive_shares * prices[day]['c']})
    if shares:
        day = evaluations[-1][1]
        curve[-1]['equity'] *= 1 - rate
        fills.append({'session': day, 'side': 'sell', 'symbol': 'SPY',
                      'quantity': shares, 'price': prices[day]['c'], 'reason': 'final_liquidation'})
    strategy = performance_metrics(curve, fills)
    passive = performance_metrics(benchmark)
    return {'strategy': strategy, 'benchmark': passive, 'risk_off_sessions': flat_sessions,
            'sessions': len(evaluations), 'excess': strategy['total_return'] - passive['total_return'],
            'passes': strategy['total_return'] > passive['total_return'] and
                      strategy['max_drawdown'] >= passive['max_drawdown'],
            'fills': fills}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True, type=Path)
    parser.add_argument('--coverage-plan', type=Path)
    args = parser.parse_args()
    root = Path.cwd()
    directory = args.output_dir
    plan = json.loads((root / 'config/volatility_curve_v1.json').read_text(encoding='utf-8'))
    if args.coverage_plan:
        revision = json.loads(args.coverage_plan.read_text(encoding='utf-8'))
        if set(revision) != {'id', 'market_data_start', 'periods', 'coverage_revision'}:
            raise ValueError('Coverage revision can only set the starting date and evaluation periods')
        plan = {**plan, **revision}
    settings = Settings.from_env(root)
    if not settings.alpaca_api_key or not settings.alpaca_secret_key:
        parser.error('Alpaca data and calendar credentials are required')
    directory.mkdir(parents=True, exist_ok=True)
    declaration = directory / 'declaration.json'
    if declaration.exists():
        if json.loads(declaration.read_text(encoding='utf-8'))['plan'] != plan:
            raise ValueError('Research directory has a different declaration')
    else:
        with declaration.open('x', encoding='utf-8') as stream:
            json.dump({'plan': plan, 'declared_at': utc_now().isoformat()}, stream, indent=2)
    short, short_source = load_series(directory, plan['series']['short'], settings.user_agent,
                                     plan['market_data_start'], plan['market_data_end_exclusive'])
    long, long_source = load_series(directory, plan['series']['long'], settings.user_agent,
                                   plan['market_data_start'], plan['market_data_end_exclusive'])
    market = AlpacaMarketData(settings.alpaca_api_key, settings.alpaca_secret_key, 'sip')
    calendar = AlpacaPaperBroker(settings.alpaca_api_key, settings.alpaca_secret_key).calendar
    sessions = cache_calendar(directory, plan, calendar)
    prices, failures = cache_prices(directory / 'prices', plan, market, lambda row: None)
    bars = prices['SPY']
    if failures or set(bars) != set(sessions):
        report = {'plan_hash': digest(plan), 'failures': failures,
                  'missing_price_sessions': sorted(set(sessions) - set(bars)),
                  'unexpected_price_sessions': sorted(set(bars) - set(sessions))}
        path = directory / f'coverage-failure-{digest(report)[:16]}.json'
        if not path.exists():
            with path.open('x', encoding='utf-8') as stream:
                json.dump(report, stream, indent=2)
        raise ValueError('SPY price archive does not match the trading calendar')
    scenarios = {str(cost): {period: simulate(sessions, bars, short, long, bounds,
                                             plan['signal_lag_sessions'], cost)
                             for period, bounds in plan['periods'].items()}
                 for cost in plan['cost_bps_each_side']}
    decision = ('retrospective_screen_only_prospective_confirmation_required'
                if all(row['passes'] for periods in scenarios.values() for row in periods.values())
                else 'rejected')
    result = {'plan_hash': digest(plan), 'source_evidence': [short_source, long_source],
              'calendar_hash': digest(sessions), 'price_hash': digest(bars),
              'decision': decision, 'scenarios': scenarios}
    output = directory / f'result-{digest(result)[:16]}.json'
    if not output.exists():
        with output.open('x', encoding='utf-8') as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
    print(json.dumps({'decision': decision, 'scenarios': {
        cost: {period: {key: value for key, value in row.items() if key != 'fills'}
               for period, row in periods.items()} for cost, periods in scenarios.items()}}))


if __name__ == '__main__':
    main()
