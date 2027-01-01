"""Exposure-matched retrospective control, never a trading signal."""
from collections import defaultdict
import json
from pathlib import Path
from statistics import median

from .dollar_attribution import observations
from .rotation_replay import panel, read
from .strategy_experiment import digest


def matched(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r['phase'],r['pick'],r['entry'][:4]].append(r)
    phases = defaultdict(lambda: dict(switches=0, informative=0, observed=0., expected=0.))
    for (phase,_,_),group in groups.items():
        switched = [r['gap_pp'] for r in group if r['rising']]
        k = len(switched)
        if not k:
            continue
        result = phases[phase]
        result['switches'] += k
        # Every k-of-n subset has the same probability. Each window appears
        # in k/n of those subsets, so the expectation needs no sampling.
        if k < len(group):
            result['informative'] += k
        result['observed'] += sum(switched)
        result['expected'] += sum(r['gap_pp'] for r in group)*(k/len(group))
    for result in phases.values():
        result['edge_pp'] = ((result['observed']-result['expected'])/result['switches'])
    return dict(phases)


def summarize(phases):
    usable = [r for r in phases.values() if r['informative']]
    if not usable:
        return dict(schedules=0)
    return dict(schedules=len(usable),positive=sum(r['edge_pp']>1e-10 for r in usable),
                median_pp=round(median(r['edge_pp'] for r in usable),4),
                median_switches=median(r['switches'] for r in usable),
                median_informative=median(r['informative'] for r in usable))


def main():
    directory = Path('research_runs/dollar-filter-v1')
    strategy = read('config/paper_trial_v1.json')['strategy']
    days,bars,inputs = panel(directory,strategy['symbols']+['UUP'])
    rows = observations(days,bars,strategy)
    report = dict(inputs=inputs,strategy=strategy,periods={})
    for pick in ('all','DBC'):
        for cutoff in ('2027','2026','2024'):
            data = [r for r in rows if r['exit'][:4]<cutoff and pick in ('all',r['pick'])]
            phases = matched(data)
            key = pick+' through '+str(int(cutoff)-1)
            report['periods'][key] = phases
            print(key,summarize(phases))
    path = directory/('matched-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False,indent=2)
    print(path)


if __name__=='__main__':
    main()
