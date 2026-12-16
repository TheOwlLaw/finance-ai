"""Offline earnings response screen using archived SEC filings and adjusted daily bars."""
from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter
import json
from pathlib import Path

from .filing_research import read_filing_research
from .guidance_backtest import event_outcome, summarize_events
from .insider_experiment import daily_prices
from .strategy_experiment import digest


def select_events(documents, prices, sessions, plan):
    selected, counts = [], Counter()
    benchmark = prices[plan['benchmark']]
    seen = set()
    for row in sorted(documents, key=lambda item: (item['filed_on'], item['accession'])):
        symbol, filed = row['symbol'], row['filed_on']
        if (symbol not in plan['symbols'] or row['form'] != '8-K' or '2.02' not in row['items']
                or not plan['filing_dates'][0] <= filed <= plan['filing_dates'][1]):
            continue
        if (symbol, filed) in seen:
            counts['duplicate_issuer_day'] += 1
            continue
        seen.add((symbol, filed))
        counts['eligible_issuer_days'] += 1
        previous = bisect_left(sessions, filed) - 1
        reaction = bisect_right(sessions, filed)
        entry, exit = reaction + 1, reaction + plan['holding_sessions']
        if previous < 0 or exit >= len(sessions):
            counts['calendar_gap'] += 1
            continue
        start, end = sessions[previous], sessions[reaction]
        bars = prices[symbol]
        if start not in bars or end not in bars:
            counts['missing_signal_prices'] += 1
            continue
        response = bars[end]['c'] / bars[start]['c'] - benchmark[end]['c'] / benchmark[start]['c']
        if response < plan['initial_relative_return_minimum']:
            counts['below_threshold'] += 1
            continue
        counts['selected'] += 1
        selected.append({'accession': row['accession'], 'symbol': symbol, 'filed_on': filed,
                         'period': filed[:4], 'content_hash': row['content_hash'],
                         'reaction_start': start, 'reaction_end': end, 'reaction_excess': response,
                         'entry_session': sessions[entry], 'primary_exit_session': sessions[exit]})
    return selected, dict(counts)


def run(plan, directory):
    calendar = json.loads((directory / 'calendar.json').read_text(encoding='utf-8'))
    sessions = [row['date'] for row in calendar['rows']]
    if digest(calendar['rows']) != calendar['rows_hash'] or sessions != sorted(set(sessions)):
        raise ValueError('Cached trading calendar failed validation')
    prices, hashes = {}, {}
    for symbol in [*plan['symbols'], plan['benchmark']]:
        cache = json.loads((directory / 'prices' / (symbol + '.json')).read_text(encoding='utf-8'))
        if (cache['symbol'], cache['feed'], cache['adjustment'], cache['start'], cache['end']) != (
                symbol, 'sip', 'all', calendar['start'], calendar['end_exclusive']):
            raise ValueError(f'Inconsistent price metadata for {symbol}')
        if digest(cache['bars']) != cache['bars_hash']:
            raise ValueError(f'Price archive failed digest verification for {symbol}')
        hashes[symbol] = cache['bars_hash']
        prices[symbol] = daily_prices(cache['bars'])
    benchmark = prices[plan['benchmark']]
    if set(benchmark) != set(sessions):
        raise ValueError('SPY price dates differ from the independent calendar')
    documents = read_filing_research(directory / 'corpus.sqlite3', limit=None)['documents']
    selected, counts = select_events(documents, prices, sessions, plan)
    scenarios, failures = {}, []
    eligible = counts.get('eligible_issuer_days', 0)
    if not eligible or (eligible-counts.get('calendar_gap', 0)-counts.get('missing_signal_prices', 0)) / eligible < plan['minimum_coverage']:
        failures.append('Insufficient signal input coverage')
    for cost in plan['cost_bps_each_side']:
        outcomes = [event_outcome(row, prices[row['symbol']], benchmark, cost) for row in selected]
        annual = {}
        for year in plan['years']:
            summary = summarize_events([row for row in outcomes if row['period'] == year])
            annual[year] = summary
            if (summary['evaluated_events'] < plan['minimum_priced_events_per_year']
                    or summary['price_coverage'] < plan['minimum_coverage']
                    or summary['missing_price_penalized_mean_excess'] is None
                    or summary['missing_price_penalized_mean_excess'] <= 0):
                failures.append(f'{year} at {cost} bps failed the sample, coverage or return criteria')
        scenarios[str(cost)] = {'annual': annual, 'outcomes': outcomes}
    return {'plan_hash': digest(plan), 'calendar_hash': calendar['rows_hash'], 'price_hashes': hashes,
            'signals': selected, 'counts': counts, 'scenarios': scenarios, 'rejection_reasons': failures,
            'decision': 'rejected' if failures else 'retrospective_screen_only_prospective_confirmation_required'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, default=Path('config/earnings_reaction_v1.json'))
    parser.add_argument('--archive', type=Path, default=Path('research_runs/explicit-guidance-tilt-v1'))
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    result = run(json.loads(args.plan.read_text(encoding='utf-8')), args.archive)
    with args.output.open('x', encoding='utf-8') as output:
        json.dump(result, output, indent=2, allow_nan=False)
    print(json.dumps({'decision': result['decision'], 'counts': result['counts'],
                      'annual': {cost: value['annual'] for cost, value in result['scenarios'].items()}}))


if __name__ == '__main__':
    main()
