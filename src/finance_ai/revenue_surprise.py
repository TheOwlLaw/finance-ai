"""Retrospective matched-quarter study. Currency values are in millions."""
from bisect import bisect_right
from decimal import Decimal
import json
from pathlib import Path
import re

from .earnings_reaction import load_panel
from .quarterly_outlook import PATTERNS, QUARTERS, score

TITLE = {
    'AMD': r'AMD Reports (first|second|third|fourth) Quarter (?:and Full Year )?(20\d\d) Financial Results',
    'NVDA': r'NVIDIA Announces Financial Results for (first|second|third|fourth) Quarter (?:and )?Fiscal (20\d\d)',
}


def quarter(word, year):
    return int(year) * 4 + QUARTERS.index(word.lower())


def extract(symbol, text):
    text = ' '.join(text.split())
    title = re.search(TITLE[symbol], text[:500], re.I)
    if not title:
        return None
    headline = re.search(r'\brevenue\b[^$]{0,85}\$([\d.]+) billion', text[title.end():900], re.I)
    label = 'Net revenue' if symbol == 'AMD' else 'Revenue'
    table = re.search(r'\b' + label + r' \$\s*([0-9]{1,3},[0-9]{3})\s+\$', text, re.I)
    if not headline or not table:
        raise ValueError('Missing quarterly revenue reconciliation')
    actual = int(table[1].replace(',', ''))
    if abs(Decimal(headline[1]) * 1000 - actual) > 50:
        raise ValueError('Table and rounded headline disagree')
    suffix = r'\$([\d.]+) billion, plus or minus (?:\$([\d.]+) million|([\d.]+)%)'
    forecasts = re.findall(PATTERNS[symbol] + suffix, text, re.I)
    if len(forecasts) != 1:
        raise ValueError('Expected one quarterly range')
    q, year, center, absolute, percent = forecasts[0]
    midpoint = Decimal(center) * 1000
    upper = midpoint + (Decimal(absolute) if absolute else midpoint * Decimal(percent) / 100)
    return quarter(*title.groups()), actual, quarter(q, year), upper


def select(docs, sessions, plan):
    previous, audit, signals = {}, [], []
    for doc in sorted(docs, key=lambda d: (d['filed_on'], d['accession'])):
        symbol, day = doc['symbol'], doc['filed_on']
        if symbol not in plan['symbols'] or doc['form'] != '8-K' or '2.02' not in doc['items']:
            continue
        matches = {extract(symbol, e['text_content']) for e in doc['exhibits']} - {None}
        if len(matches) != 1:
            raise ValueError(f'Unresolved release {symbol} {day}')
        period, actual, target, upper = matches.pop()
        row = dict(symbol=symbol, accession=doc['accession'], filed_on=day, period=day[:4],
                   fiscal_quarter=period, actual=actual, target=target, upper=str(upper),
                   hashes=sorted(e['content_hash'] for e in doc['exhibits']), status='initial')
        audit.append(row)
        prior = previous.get(symbol)
        previous[symbol] = row
        if not prior:
            continue
        if prior['target'] != period or prior['filed_on'] >= day or prior['fiscal_quarter'] + 1 != period:
            raise ValueError('Invalid same-quarter pairing')
        row.update(previous=prior['accession'], previous_upper=prior['upper'], status='within_or_below')
        if actual <= Decimal(prior['upper']):
            continue
        entry = bisect_right(sessions, day) + 1
        row.update(status='selected', entry_session=sessions[entry],
                   primary_exit_session=sessions[entry + plan['holding_sessions'] - 1])
        signals.append(row)
    return audit, signals


if __name__ == '__main__':
    plan = json.loads(Path('config/revenue_surprise_v1.json').read_text(encoding='utf8'))
    directory = Path('research_runs/explicit-guidance-tilt-v1')
    calendar, sessions, prices, hashes, docs = load_panel(plan, directory)
    audit, signals = select(docs, sessions, plan)
    paired = sum('previous' in r for r in audit)
    print('paired', paired, 'selected', len(signals))
    score(plan, calendar, hashes, prices, audit, signals, paired == 20, directory.parent, 'revenue-surprise')
