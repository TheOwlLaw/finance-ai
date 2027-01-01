"""Offline comparison of adjacent fiscal-quarter outlooks, in billions of dollars."""
from bisect import bisect_right
from decimal import Decimal
import json
from pathlib import Path
import re
from statistics import fmean

from .earnings_reaction import load_panel
from .guidance_backtest import event_outcome
from .strategy_experiment import digest


QUARTERS = ('first', 'second', 'third', 'fourth')
PERIOD = r'(first|second|third|fourth) quarter of (?:fiscal )?(20\d\d)'
PATTERNS = {
    'AMD': r'For the ' + PERIOD + r', AMD expects revenue to be approximately ',
    'NVDA': r'outlook for the ' + PERIOD + r' is as follows:\s*[•]?\s*Revenue is expected to be ',
}


def estimates(symbol, text):
    pattern = PATTERNS[symbol] + r'\$([0-9]+(?:\.[0-9]+)?) billion, plus or minus'
    for match in re.finditer(pattern, ' '.join(text.split()), re.I):
        q, year, value = match.groups()
        yield int(year) * 4 + QUARTERS.index(q.lower()), Decimal(value)


def select(documents, sessions, plan):
    last, audit, signals = {}, [], []
    for doc in sorted(documents, key=lambda d: (d['filed_on'], d['accession'])):
        symbol, day = doc['symbol'], doc['filed_on']
        if symbol not in plan['symbols'] or doc['form'] != '8-K' or '2.02' not in doc['items']:
            continue
        matches = {(q, value) for e in doc['exhibits'] for q, value in estimates(symbol, e['text_content'])}
        row = dict(symbol=symbol, filed_on=day, accession=doc['accession'], period=day[:4],
                   hashes=sorted(e['content_hash'] for e in doc['exhibits']))
        audit.append(row)
        prior = last.pop(symbol, None)
        if len(matches) != 1:
            row['status'] = 'conflict' if matches else 'missing'
            continue
        quarter, value = matches.pop()
        row.update(quarter=quarter, midpoint=str(value), status='unpaired')
        last[symbol] = row
        if not prior or prior['quarter'] + 1 != quarter or prior['filed_on'] >= day:
            continue
        growth = value / Decimal(prior['midpoint']) - 1
        row.update(growth=float(growth), previous=prior['accession'], status='below_threshold')
        if growth < Decimal(str(plan['minimum_growth'])):
            continue
        entry = bisect_right(sessions, day) + 1
        exit_index = entry + plan['holding_sessions'] - 1
        if exit_index >= len(sessions):
            raise ValueError('Missing evaluation sessions')
        row.update(status='selected', entry_session=sessions[entry], primary_exit_session=sessions[exit_index])
        signals.append(row)
    return audit, signals


def main():
    plan = json.loads(Path('config/quarterly_outlook_v1.json').read_text(encoding='utf8'))
    directory = Path('research_runs/explicit-guidance-tilt-v1')
    calendar, sessions, prices, hashes, docs = load_panel(plan, directory)
    audit, signals = select(docs, sessions, plan)
    print('filings', len(audit), 'paired', sum('growth' in r for r in audit), 'selected', len(signals))
    passed = not any(r['status'] in ('missing', 'conflict') for r in audit)
    score(plan, calendar, hashes, prices, audit, signals, passed, directory.parent, 'quarterly-outlook')


def score(plan, calendar, hashes, prices, audit, signals, passed, directory, name):
    results = {}
    for cost in plan['cost_bps']:
        rows = [event_outcome(s, prices[s['symbol']], prices[plan['benchmark']], cost) for s in signals]
        results[str(cost)] = rows
        for key, groups in [('period', plan['periods']), ('symbol', plan['symbols'])]:
            for group in groups:
                values = [r['excess_return'] for r in rows if r[key] == group]
                mean = fmean(values) if values and None not in values else None
                print(cost, group, len(values), f'{mean:.2%}' if mean is not None else 'incomplete')
                passed &= len(values) >= (2 if key == 'period' else 1) and mean is not None and mean > 0
    report = dict(plan=plan, calendar_hash=calendar['rows_hash'], price_hashes=hashes,
                  audit=audit, results=results, passed=passed)
    output = directory / f'{name}-{digest(report)[:16]}.json'
    if not output.exists():
        with output.open('x', encoding='utf8') as stream:
            json.dump(report, stream, indent=2, allow_nan=False)
    print(output, 'passed', passed)


if __name__ == '__main__':
    main()
