"""Reconcile excess log wealth by rebalance interval and realized SPY direction."""
from collections import Counter
import json
from math import isclose, log, log1p
from pathlib import Path
from statistics import fmean

from .rotation_replay import challenger, liquidated, panel, read
from .strategy_experiment import choose_target, digest, simulate


def attribute(run, bars, bps):
    pieces = Counter()
    assets = Counter()
    decisions = run['decisions']
    for i, decision in enumerate(decisions):
        first = decision['fill_session']
        if i+1 < len(decisions):
            last, field = decisions[i+1]['fill_session'], 'o'
        else:
            last, field = run['end'], 'c'

        def growth(symbol):
            return log(bars[symbol][last][field]/bars[symbol][first]['o']) if symbol else 0.

        spy = growth('SPY')
        symbol = decision['target']
        relative = growth(symbol)-spy
        pieces['rising' if spy > 0 else 'flat_or_falling'] += relative
        assets[symbol or 'cash'] += relative

    invested = run['final_holding'] is not None
    sells = sum(f['quantity'] < 0 for f in run['fills'])
    buys = len(run['fills'])-sells
    if buys != sells+int(invested):
        raise ValueError('Unbalanced replay')
    rate = bps/10000
    pieces['cost'] = (buys-1)*(log1p(-rate)-log1p(rate))
    net = liquidated(run['equity_curve'], invested, bps)['net']
    benchmark = liquidated(run['benchmark_curve'], True, bps)['net']
    total = log1p(net)-log1p(benchmark)
    if not isclose(sum(pieces.values()), total, abs_tol=1e-10):
        raise ValueError('Attribution does not reconcile')
    return dict(components=dict(pieces), assets=dict(assets), total=total)


def aggregate(rows, field):
    keys = sorted(set().union(*(r[field] for r in rows)))
    return {k: round(100*fmean(r[field].get(k, 0.) for r in rows), 2) for k in keys}


def main():
    directory = Path('research_runs')/read('config/breadth_credit_v1.json')['id']
    strategy = read('config/paper_trial_v1.json')['strategy']
    days, bars, inputs = panel(directory, strategy['symbols'])
    report = dict(inputs=inputs, strategy=strategy, cost_bps=10, runs={})
    for start, end in [('2017-01-01',days[-1]),('2017-01-01','2023-12-31'),('2024-01-01',days[-1])]:
        starts = [day for day in days if start <= day <= end][:21]
        if len(starts) != 21:
            raise ValueError('Incomplete start set')
        for name, selector in [('momentum',choose_target),('challenger',challenger)]:
            rows = []
            for first in starts:
                run = simulate(days,bars,strategy,first,end,'SPY',100,10,selector=selector)
                rows.append(dict(start=first, end=run['end'], **attribute(run,bars,10)))
            key = '/'.join([start,end,name])
            report['runs'][key] = rows
            print(key, aggregate(rows,'components'), aggregate(rows,'assets'),
                  'total', round(100*fmean(r['total'] for r in rows),2))
    path = directory/('attribution-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,indent=2,allow_nan=False)
    print(path)


if __name__ == '__main__':
    main()
