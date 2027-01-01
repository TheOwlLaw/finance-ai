"""Separate the effect of growth-fund signals from the asset actually held."""
from pathlib import Path
import json
from statistics import mean

from .leader_retention import signals, carried
from .leadership_ramp import ramp
from .retention_proxies import load
from .rotation_replay import panel, read
from .strategy_experiment import digest

FUNDS = ('QQQ','VUG')


def effects(gaps):
    # Split the interaction equally by averaging the two substitution orders.
    a,b,c,d = [gaps[s+'/'+h] for s in FUNDS for h in FUNDS]
    return dict(signal=((c-a)+(d-b))/2, asset=((b-a)+(d-c))/2, total=d-a)


def cross(window, bars, decisions):
    spy = ramp(window,bars,dict.fromkeys(window,'SPY'),21,10)
    gaps = {}
    paths = {}
    for signal in FUNDS:
        picks = carried(window,*decisions[signal],21)
        paths[signal] = picks
        for asset in FUNDS:
            orders = {d:asset if s=='QQQ' else s for d,s in picks.items()}
            result = ramp(window,bars,orders,21,10)
            gaps[signal+'/'+asset] = result['net']-spy['net']
    diff = sum(paths['QQQ'][d]!=paths['VUG'][d] for d in window)
    return dict(start=window[0],gaps=gaps,effects=effects(gaps),changed=diff,decisions=len(window))


def main():
    directory = Path('research_runs/dollar-filter-v1')
    strategy = read('config/paper_trial_v1.json')['strategy']
    days,bars,source = panel(directory,strategy['symbols'])
    alt,other = load(days,directory)
    bars['VUG'] = alt['VUG']
    # Keep the internal growth slot named QQQ to compare otherwise identical paths.
    decisions = {s:signals(days,dict(bars,QQQ=bars[s]),strategy) for s in FUNDS}
    report = dict(source=source,other=other,bps=10,periods={})
    for start,end in [('2017','2023-12-31'),('2024',days[-1]),('2017',days[-1])]:
        period = [d for d in days if start<=d<=end]
        rows = [cross(period[i:],bars,decisions) for i in range(21)]
        report['periods'][start+'/'+end] = rows
        print(start,end,round(mean(r['changed']/r['decisions'] for r in rows)*100,2),flush=True)
        for field in ('gaps','effects'):
            print({key:round(mean(r[field][key] for r in rows),3) for key in rows[0][field]},flush=True)
    path = directory/('growth-cross-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False)
    print(path)


if __name__=='__main__':
    main()
