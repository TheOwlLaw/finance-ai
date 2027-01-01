"""Test whether a positive leader relies on gains expiring before rebalance."""
from pathlib import Path
import json
from statistics import mean, median

from .breadth_credit import independent_starts, read
from .fading_leader import outcome
from .rotation_replay import panel
from .strategy_experiment import choose_target, digest


def expiring(history, strategy):
    n = strategy['lookback']
    if (n != 126 or strategy['rebalance_sessions'] != 21 or strategy['kind'] != 'momentum'
            or any(len(history[s]) < 127 for s in strategy['symbols'])):
        raise ValueError('Expected complete frozen momentum history')
    pick = choose_target(history, strategy)
    shorter = choose_target(history, dict(strategy, lookback=n-21))
    return pick if pick and shorter is None else None


def evaluate(days, bars, strategy):
    signals = {}
    for i in range(126, len(days)):
        if days[i] < '2017-01-01':
            continue
        history = {s:[bars[s][d]['c'] for d in days[i-126:i+1]] for s in strategy['symbols']}
        symbol = expiring(history, strategy)
        if symbol:
            signals[i] = symbol
    rows = []
    for i in independent_starts(list(signals)):
        if i+21 >= len(days):
            continue
        row = outcome(days, bars, i, signals[i], 10)
        row['gap'] = row['leader'] - row['spy']
        row['actual_cash_signal'] = choose_target(
            {s:[bars[s][d]['c'] for d in days[i-105:i+22]] for s in strategy['symbols']},
            strategy) is None
        rows.append(row)
    return dict(last=days[-1], matches=len(signals), completed=rows,
                pending=[days[i] for i in independent_starts(list(signals)) if i+21 >= len(days)])


def main():
    strategy = read('config/paper_trial_v1.json')['strategy']
    days, bars, inputs = panel(Path('research_runs/dollar-filter-v1'), strategy['symbols'])
    result = evaluate(days, bars, strategy)
    result.update(inputs=inputs, strategy=strategy)
    folder = Path('research_runs/expiring-momentum')
    folder.mkdir(exist_ok=True)
    path = folder/(digest(result)+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
    rows = result['completed']
    print(path, days[-1], result['matches'], result['pending'])
    for group in (rows, [r for r in rows if r['day'] >= '2024'], [r for r in rows if r['symbol']=='DBC']):
        if group:
            print(len(group), sum(r['actual_cash_signal'] for r in group),
                  sum(r['gap']>0 for r in group), mean(r['leader'] for r in group),
                  mean(r['gap'] for r in group), median(r['gap'] for r in group))
    for row in rows[-5:]:
        print(row)


if __name__ == '__main__':
    main()
