"""Retrospective attribution using matched average daily opening GLD exposure."""
import json
from math import isclose
from pathlib import Path
from statistics import median

from .overnight_stress import holdings, relative
from .rotation_replay import liquidated, panel, read
from .session_components import components, selector
from .strategy_experiment import digest, simulate


def initial_weight(ratios, target):
    if target in (0,1):
        return target
    low,high = 0.,1.
    for _ in range(48):
        w = (low+high)/2
        average = sum(w*r/(1-w+w*r) for r in ratios)/len(ratios)
        if average<target:
            low = w
        else:
            high = w
    return (low+high)/2


def compare(run, days, bars, bps):
    decisions = {d['fill_session']:d['target'] for d in run['decisions']}
    active = None
    count = 0
    for day in days:
        active = decisions.get(day,active)
        count += active=='GLD'
    exposure = count/len(days)
    def growth(symbol,day,field):
        return bars[symbol][day][field]/bars[symbol][days[0]]['o']
    ratios = [growth('GLD',d,'o')/growth('SPY',d,'o') for d in days]
    weight = initial_weight(ratios,exposure)
    fee = bps/10000
    def ending(symbol):
        return growth(symbol,days[-1],'c')*(1-fee)/(1+fee)
    passive = weight*ending('GLD')+(1-weight)*ending('SPY')
    active_net = liquidated(run['equity_curve'],run['final_holding'] is not None,bps)['net']
    rows = holdings(run,bars)
    from math import exp
    if not isclose(ending('SPY')*exp(relative(rows,[],bps)),1+active_net,abs_tol=1e-10):
        raise ValueError('Unreconciled replay')
    skip = {i for i,r in enumerate(rows) if r['symbol']!='GLD'}
    timing = ending('SPY')*exp(relative(rows,skip,bps))
    return dict(first=days[0],last=days[-1],exposure=exposure,initial=weight,
                passive=passive-1,overnight=active_net,gold_timing=timing-1,spy=ending('SPY')-1)


def main():
    directory = Path('research_runs/dollar-filter-v1')
    strategy = read('config/paper_trial_v1.json')['strategy']
    days,bars,inputs = panel(directory,strategy['symbols'])
    data = components(days,bars)
    report = dict(inputs=inputs,strategy=strategy,bps=10,periods={})
    for start,end in [('2017-01-01',days[-1]),('2017-01-01','2023-12-31'),('2024-01-01',days[-1])]:
        period = [d for d in days if start<=d<=end]
        results = []
        for index,first in enumerate(period[:21]):
            run = simulate(days,data,strategy,first,end,'SPY',100,10,selector=selector('overnight'))
            results.append(compare(run,period[index:],bars,10))
        report['periods'][start+'/'+end] = results
        print(start,end,{k:round(100*median(r[k] for r in results),2) for k in results[0] if k not in ('first','last')})
        for key in ('overnight','gold_timing'):
            gaps = [r[key]-r['passive'] for r in results]
            print(key,sum(g>1e-10 for g in gaps),round(100*median(gaps),2),flush=True)
    path = directory/('gold-exposure-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False,indent=2)
    print(path)


if __name__=='__main__':
    main()
