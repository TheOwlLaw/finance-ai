"""Contrast UUP timing with a prior-month SPY relative strength rule."""
import json
from pathlib import Path
from statistics import fmean, median

from .dollar_attribution import observations
from .dollar_matched import matched, summarize
from .rotation_replay import panel, read
from .strategy_experiment import choose_target, digest


def state(days, bars, i, pick):
    if i < 21:
        raise ValueError('Need 22 completed closes')
    def change(s):
        return bars[s][days[i]]['c']/bars[s][days[i-21]]['c']-1
    spy, asset = change('SPY'), change(pick)
    return spy>0, asset>0, spy>asset


def compare(rows):
    groups = []
    for phase in range(21):
        differences = [r['gap_pp']*(1 if r['rising'] else -1) for r in rows
                       if r['phase']==phase and r['rising']!=r['state'][2]]
        if differences:
            groups.append(dict(phase=phase,n=len(differences),mean_pp=fmean(differences)))
    # Stratify the random control by both return signs and which fund led.
    controls = matched([dict(r,pick=(r['pick'],tuple(r['state']))) for r in rows])
    return dict(disagreements=groups,controls=controls)


def analogues(rows, current):
    selected = []
    for r in rows:
        if (r['pick']==current['pick'] and r['state']==current['state']
                and r['rising']==current['rising']
                and (not selected or r['index']-selected[-1]['index']>=21)):
            selected.append(r)
    return selected


def main():
    directory = Path('research_runs/dollar-filter-v1')
    strategy = read('config/paper_trial_v1.json')['strategy']
    days,bars,inputs = panel(directory,strategy['symbols']+['UUP'])
    rows = observations(days,bars,strategy)
    for r in rows:
        r['state'] = state(days,bars,r['index'],r['pick'])
    pick = choose_target({s:[v[d]['c'] for d in days] for s,v in bars.items()},strategy)
    current = dict(day=days[-1],pick=pick,state=state(days,bars,len(days)-1,pick),
                   rising=bars['UUP'][days[-1]]['c']>bars['UUP'][days[-22]]['c'])
    print(current)
    report = dict(inputs=inputs,strategy=strategy,current=current,periods={})
    report['analogues'] = analogues(rows,current)
    print([(r['signal'],round(r['gap_pp'],3)) for r in report['analogues']])
    for symbol in ('all','DBC'):
        for cutoff in ('2027','2026','2024'):
            key = symbol+' through '+str(int(cutoff)-1)
            result = compare([r for r in rows if r['exit'][:4]<cutoff and symbol in ('all',r['pick'])])
            report['periods'][key] = result
            groups = result['disagreements']
            print(key,len(groups),sum(g['mean_pp']>0 for g in groups),
                  round(median(g['mean_pp'] for g in groups),3),median(g['n'] for g in groups),
                  summarize(result['controls']))
    path = directory/('relative-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False,indent=2)
    print(path)


if __name__=='__main__':
    main()
