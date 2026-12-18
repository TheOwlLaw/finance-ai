"""Explain the frozen momentum choice using only pre-entry daily closes."""
from datetime import date
import json
from pathlib import Path

from .overnight_rank import stress
from .strategy_experiment import choose_target, digest, normalize_bars
from .timeutils import parse_timestamp


def sensitivity(history, strategy):
    """Neutralize the same close-to-close return across all candidates."""
    symbols = strategy['symbols']
    n = strategy['lookback']
    if strategy['kind'] != 'momentum' or any(len(history[s]) < n+1 for s in symbols):
        raise ValueError('Complete momentum window required')
    original = choose_target(history, strategy)
    changes = []
    for i in range(-n, 0):
        scores = {}
        for symbol in symbols:
            c = history[symbol]
            scores[symbol] = (c[-1]/c[-n-1])/(c[i]/c[i-1])-1
        leader = min(symbols,key=lambda s:(-scores[s],s))
        alternative = leader if scores[leader]>0 else None
        if alternative != original:
            changes.append(dict(offset=i,alternative=alternative))
    return changes


def hurdles(history, strategy):
    # At t+21, the 126-session comparison price is the close at t-105.
    offset = strategy['lookback'] - strategy['rebalance_sessions']
    if offset < 0 or any(len(history[s]) <= offset for s in strategy['symbols']):
        raise ValueError('Missing comparison close')
    return {s: history[s][-offset-1]/history[s][-1]-1 for s in strategy['symbols']}


def explain(history, strategy):
    symbols = strategy['symbols']
    if strategy['lookback'] != 126 or any(len(v) < 127 for v in history.values()):
        raise ValueError('Need two consecutive 63-session windows')
    original = choose_target(history, strategy)
    rows = {}
    for symbol, c in history.items():
        rows[symbol] = dict(earlier=c[-64]/c[-127]-1, recent=c[-1]/c[-64]-1,
                            month=c[-1]/c[-22]-1, full=c[-1]/c[-127]-1)
    flat = []
    for i in range(1, 22):
        scenario = {s: history[s]+[history[s][-1]]*i for s in symbols}
        flat.append(choose_target(scenario, strategy))
    change = next((i for i,s in enumerate(flat,1) if s != original), None)
    return dict(original=original, changes=sensitivity(history,strategy), rows=rows, flat=flat, first_change=change,
                positive=sum(rows[s]['full']>0 for s in symbols), universe=len(symbols))


def load_context(root, day, expected_sha):
    if date.fromisoformat(day).isoformat() != day:
        raise ValueError('Invalid date')
    path = root/'research_runs'/'cross-market-shadow-v1'/(day+'.json')
    record = json.loads(path.read_bytes())
    p = record['payload']
    if (record['sha'] != expected_sha or digest(p) != expected_sha or p['result']['day'] != day
            or parse_timestamp(p['observed']) >= parse_timestamp(p['next_open'])):
        raise ValueError('Unverified forecast')
    symbols = p['strategy']['symbols'] + ['USO','DBA','DBB']
    days, bars = normalize_bars(p['bars'],symbols,'SPY')
    if days != p['days'] or days[-1] != day:
        raise ValueError('Mismatched sessions')
    result = explain({s:[bars[s][d]['c'] for d in days] for s in symbols},p['strategy'])
    if result['original'] != p['result']['original']:
        raise ValueError('Momentum choice did not reproduce')
    result['hurdles'] = hurdles({s:[bars[s][d]['c'] for d in days] for s in p['strategy']['symbols']}, p['strategy'])
    result['overnight'] = stress(days,bars,p['strategy'])
    for change in result['changes']:
        change['day'] = days[change['offset']]
    return result


if __name__ == '__main__':
    import sys
    print(json.dumps(load_context(Path.cwd(),sys.argv[1],sys.argv[2]),indent=2))
