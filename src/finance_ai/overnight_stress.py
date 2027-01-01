"""Hindsight stress test of continuous holdings in the overnight ranking."""
from collections import Counter
from itertools import groupby
import json
from math import isclose, log, log1p
from pathlib import Path
from statistics import median

from .rotation_attribution import attribute
from .rotation_replay import panel, read
from .session_components import components, selector
from .strategy_experiment import digest, simulate


def holdings(run, bars):
    starts = [next(group) for _,group in groupby(run['decisions'],key=lambda d:d['target'])]
    rows = []
    for i,start in enumerate(starts):
        first = start['fill_session']
        symbol = start['target']
        if i+1<len(starts):
            last,field = starts[i+1]['fill_session'],'o'
        else:
            last,field = run['end'],'c'

        def growth(s):
            return log(bars[s][last][field]/bars[s][first]['o']) if s else 0.

        rows.append(dict(symbol=symbol,start=first,end=last,field=field,
                         gross=growth(symbol)-growth('SPY')))
    return rows


def relative(rows, omitted, bps):
    picks = ['SPY' if i in omitted else r['symbol'] for i,r in enumerate(rows)]
    buys = sum(symbol is not None for symbol,_ in groupby(picks))
    rate = bps/10000
    return (sum(r['gross'] for i,r in enumerate(rows) if i not in omitted)
            + (buys-1)*(log1p(-rate)-log1p(rate)))


def stress(run,bars,bps):
    rows = holdings(run,bars)
    order = sorted((i for i,r in enumerate(rows) if r['gross']>0),
                   key=lambda i:-rows[i]['gross'])
    values = [relative(rows,order[:n],bps) for n in range(3)]
    if not isclose(values[0],attribute(run,bars,bps)['total'],abs_tol=1e-10):
        raise ValueError('Reconstruction mismatch')
    return dict(holdings=rows,best=order[:2],log_excess=values)


def main():
    directory = Path('research_runs/dollar-filter-v1')
    strategy = read('config/paper_trial_v1.json')['strategy']
    days,bars,inputs = panel(directory,strategy['symbols'])
    data = components(days,bars)
    report = dict(inputs=inputs,strategy=strategy,bps=10,runs=[])
    for first in [d for d in days if d>='2024-01-01'][:21]:
        run = simulate(days,data,strategy,first,days[-1],'SPY',100,10,selector=selector('overnight'))
        report['runs'].append(stress(run,bars,10))
    if len(report['runs'])!=21:
        raise ValueError('Missing starts')
    for n in range(3):
        values = [r['log_excess'][n] for r in report['runs']]
        print(n,sum(v>1e-10 for v in values),round(100*median(values),3))
    print(Counter(r['holdings'][r['best'][0]]['symbol'] for r in report['runs'] if r['best']))
    reduced = dict(strategy,symbols=[s for s in strategy['symbols'] if s!='GLD'])
    report['without_gold'] = {}
    for start in ('2017-01-01','2024-01-01'):
        values = []
        for first in [d for d in days if d>=start][:21]:
            run = simulate(days,data,reduced,first,days[-1],'SPY',100,10,selector=selector('overnight'))
            values.append(attribute(run,bars,10)['total'])
        report['without_gold'][start] = values
        print('without GLD',start,sum(v>1e-10 for v in values),round(100*median(values),3))
    path = directory/('overnight-stress-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False,indent=2)
    print(path)


if __name__=='__main__':
    main()
