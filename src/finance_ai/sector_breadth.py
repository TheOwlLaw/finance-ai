"""Historical sector breadth test using prior closes and one decision per week."""
from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
from statistics import fmean

from .config import Settings
from .guidance_experiment import cache_calendar, cache_prices
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import digest
from .timeutils import utc_now
from .volatility_curve import simulate_open_cash


def weekly_positions(sessions, prices, symbols, bounds, lookback, minimum_positive):
    """Map evaluation dates to a position and the prior-close decision date."""
    week_seen = None
    positions = {}
    for index, day in enumerate(sessions):
        if not bounds[0] <= day <= bounds[1]:
            continue
        week = date.fromisoformat(day).isocalendar()[:2]
        if week != week_seen:
            history = sessions[max(0, index - lookback):index]
            if len(history) != lookback:
                raise ValueError(f'Insufficient history before {day}')
            positive = 0
            for symbol in symbols:
                closes = [prices[symbol][session]['c'] for session in history]
                positive += closes[-1] > fmean(closes)
            position = positive < minimum_positive, history[-1]
            week_seen = week
        positions[day] = position
    return positions


def evaluate(plan, sessions, prices):
    symbols = [row['symbol'] for row in plan['issuers']]
    benchmark = plan['benchmark']
    if any(set(prices[symbol]) != set(sessions) for symbol in [*symbols, benchmark]):
        raise ValueError('Sector and SPY price dates must match the trading calendar')
    scenarios = {str(cost): {} for cost in plan['cost_bps_each_side']}
    for period, bounds in plan['periods'].items():
        breadth = weekly_positions(sessions, prices, symbols, bounds, plan['lookback'],
                                   plan['minimum_positive_sectors'])
        trend = weekly_positions(sessions, prices, [benchmark], bounds, plan['lookback'], 1)
        for cost in plan['cost_bps_each_side']:
            book = simulate_open_cash(sessions, prices[benchmark], bounds, cost, lambda _, day: breadth[day])
            control = simulate_open_cash(sessions, prices[benchmark], bounds, cost, lambda _, day: trend[day])
            excess_vs_trend = book['strategy']['total_return'] - control['strategy']['total_return']
            scenarios[str(cost)][period] = {
                'breadth': book, 'spy_trend': control, 'excess_vs_spy_trend': excess_vs_trend,
                'passes': book['passes'] and excess_vs_trend > 0,
            }
    return scenarios


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True, type=Path)
    args = parser.parse_args()
    root = Path.cwd()
    directory = args.output_dir
    plan = json.loads((root / 'config/sector_breadth_v1.json').read_text(encoding='utf-8'))
    settings = Settings.from_env(root)
    if not settings.alpaca_api_key or not settings.alpaca_secret_key:
        parser.error('Alpaca data and calendar credentials are required')
    directory.mkdir(parents=True, exist_ok=True)
    declaration = directory / 'declaration.json'
    if declaration.exists():
        if json.loads(declaration.read_text(encoding='utf-8'))['plan'] != plan:
            raise ValueError('Study directory contains a different declaration')
    else:
        with declaration.open('x', encoding='utf-8') as stream:
            json.dump({'plan': plan, 'declared_at': utc_now().isoformat()}, stream, indent=2)
    market = AlpacaMarketData(settings.alpaca_api_key, settings.alpaca_secret_key, 'sip')
    calendar = AlpacaPaperBroker(settings.alpaca_api_key, settings.alpaca_secret_key).calendar
    sessions = cache_calendar(directory, plan, calendar)
    prices, failures = cache_prices(directory / 'prices', plan, market, lambda row: print(json.dumps(row)))
    if failures:
        raise ValueError(f'Price source failed for {sorted(failures)}')
    scenarios = evaluate(plan, sessions, prices)
    passed = all(row['passes'] for periods in scenarios.values() for row in periods.values())
    result = {'plan_hash': digest(plan), 'calendar_hash': digest(sessions),
              'price_hashes': {symbol: digest(rows) for symbol, rows in prices.items()},
              'decision': 'retrospective_screen_only_prospective_confirmation_required' if passed else 'rejected',
              'scenarios': scenarios}
    output = directory / f'result-{digest(result)[:16]}.json'
    if not output.exists():
        with output.open('x', encoding='utf-8') as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
    print(result['decision'])
    for cost, periods in scenarios.items():
        for period, row in periods.items():
            book, trend = row['breadth'], row['spy_trend']
            print(json.dumps({'period': period, 'cost_bps': int(cost), 'passes': row['passes'],
                              'breadth_return': book['strategy']['total_return'],
                              'breadth_drawdown': book['strategy']['max_drawdown'],
                              'gross_spy': book['benchmark']['total_return'],
                              'spy_drawdown': book['benchmark']['max_drawdown'],
                              'spy_trend_return': trend['strategy']['total_return'],
                              'cash_sessions': book['risk_off_sessions']}))


if __name__ == '__main__':
    main()
