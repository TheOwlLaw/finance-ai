"""Does negative stock/bond correlation improve a quarterly trend exit?"""
import json
from math import isfinite
from pathlib import Path
from statistics import correlation, median

from .breadth_credit import independent_starts
from .fading_leader import outcome
from .rotation_replay import compare, panel, read, summary
from .strategy_experiment import digest


def signal(history):
    moves = {}
    trends = {}
    for symbol in ('SPY', 'IEF'):
        prices = history[symbol][-64:]
        if len(prices) != 64 or any(not isfinite(p) or p <= 0 for p in prices):
            raise ValueError('Expected 64 positive closes')
        moves[symbol] = [b/a-1 for a,b in zip(prices, prices[1:])]
        trends[symbol] = prices[-1]/prices[0]-1
    rho = None
    if all(len(set(m)) > 1 for m in moves.values()):
        rho = correlation(moves['SPY'], moves['IEF'])
    cash = 'SPY' if trends['SPY'] > 0 else None
    rising = cash or ('IEF' if trends['IEF'] > 0 else None)
    guarded = rising if rho is not None and rho < 0 else cash
    return dict(cash=cash, rising=rising, guarded=guarded, rho=rho, returns=trends)


def evaluate(days, bars, strategy, start, end, bps):
    variants = {}
    for name in ('guarded', 'cash', 'rising'):
        def pick(history, strategy):
            return signal(history)[name]
        variants[name] = compare(days, bars, strategy, start, end, bps, selector=pick)
    stats = summary(variants['guarded'])
    for name in ('cash','rising'):
        delta = []
        for a,b in zip(variants['guarded'], variants[name], strict=True):
            if a['start'] != b['start'] or a['end'] != b['end']:
                raise ValueError('Unmatched periods')
            delta.append(a['challenger']['net'] - b['challenger']['net'])
        stats[name] = dict(summary(variants[name])['challenger'],
                           guarded_wins=sum(d > 0 for d in delta),
                           gap_pp=round(100*median(delta),2))
    return dict(stats=stats, paths=variants)


def episodes(days, bars, bps=10):
    triggers = {'IEF': [], 'cash': []}
    for i in range(63, len(days)):
        if days[i] < '2017-01-01':
            continue
        prices = {s:[bars[s][d]['c'] for d in days[i-63:i+1]] for s in ('SPY','IEF')}
        pick = signal(prices)['guarded']
        if pick != 'SPY':
            triggers[pick or 'cash'].append(i)
    results = {}
    for name, indices in triggers.items():
        rows = []
        for i in independent_starts(indices):
            if i+21 >= len(days):
                continue
            row = outcome(days, bars, i, 'IEF', bps)
            row['ief'] = row.pop('leader')
            row['gap'] = (row['ief'] if name=='IEF' else 0) - row['spy']
            rows.append(row)
        results[name] = rows
    return results


def main():
    strategy = read('config/paper_trial_v1.json')['strategy']
    days,bars,inputs = panel(Path('research_runs/dollar-filter-v1'),strategy['symbols'])
    report = dict(inputs=inputs, strategy=strategy, periods={}, episodes=episodes(days,bars))
    for start,end,bps in [('2017-01-01',days[-1],10), ('2017-01-01','2023-12-31',10),
                          ('2024-01-01',days[-1],10), ('2017-01-01',days[-1],30)]:
        key = f'{start}/{end}/{bps}'
        result = evaluate(days,bars,strategy,start,end,bps)
        report['periods'][key] = result
        print(key, result['stats'], flush=True)
    folder = Path('research_runs/bond-hedge')
    folder.mkdir(exist_ok=True)
    path = folder/(digest(report)+'.json')
    if not path.exists():
        with path.open('x') as f:
            json.dump(report,f,allow_nan=False)
    print(path)


if __name__ == '__main__':
    main()
