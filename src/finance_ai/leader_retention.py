"""Keep prior non-SPY leaders while their 126-session relative return holds."""
import json
from pathlib import Path
from statistics import median

from .leadership_ramp import ramp
from .rotation_replay import panel, read
from .strategy_experiment import digest
from .unanimous_leader import select


def signals(days, bars, strategy):
    entries, eligible = {}, {}
    for i in range(127,len(days)):
        history = {s:[bars[s][d]['c'] for d in days[i-127:i]] for s in strategy['symbols']}
        entries[days[i]] = select(history,strategy)
        gross = {s:v[-1]/v[0] for s,v in history.items()}
        eligible[days[i]] = [s for s in gross if s!='SPY' and gross[s]>=gross['SPY']]
    return entries, eligible


def carried(days, entries, eligible, count):
    positions = [None]*count
    targets = {}
    for i, day in enumerate(days):
        slot = i % count
        old = positions[slot]
        positions[slot] = old if old in eligible[day] else entries[day]
        targets[day] = positions[slot]
    return targets


def continuation(days, marks, cutoff):
    start = next(i for i,d in enumerate(days) if d >= cutoff)
    if not start:
        raise ValueError('Need preceding close')
    initial = peak = marks[days[start-1]]
    loss = 0.
    for d in days[start:]:
        peak = max(peak,marks[d])
        loss = min(loss,marks[d]/peak-1)
    return dict(net=100*(marks[days[-1]]/initial-1), drawdown=100*loss)


def main():
    directory = Path('research_runs/dollar-filter-v1')
    strategy = read('config/paper_trial_v1.json')['strategy']
    days, bars, inputs = panel(directory, strategy['symbols'])
    entries, eligible = signals(days,bars,strategy)
    passive = dict.fromkeys(days,'SPY')
    report = dict(inputs=inputs,entries=entries,eligible=eligible,bps=10,count=21,periods={})
    for start,end in [('2017',days[-1]),('2017','2023-12-31'),('2024',days[-1])]:
        period = [d for d in days if start<=d<=end]
        rows = []
        for i in range(21):
            window = period[i:]
            picks = carried(window,entries,eligible,21)
            plans = dict(keep=picks,reset=entries,spy=passive)
            row = {name:ramp(window,bars,targets,21,10) for name,targets in plans.items()}
            rows.append(dict(start=window[0],**row))
        report['periods'][start+'/'+end] = rows
        print(start,end)
        for name in plans:
            print(name,[round(median(r[name][k] for r in rows),2) for k in ('net','drawdown','trades')])
        for name in ('reset','spy'):
            gaps = [r['keep']['net']-r[name]['net'] for r in rows]
            print(name,sum(g>0 for g in gaps),round(median(gaps),2))
    continued = []
    full = [d for d in days if d >= '2017']
    for i in range(21):
        window = full[i:]
        row = {}
        for name, targets in [('keep',carried(window,entries,eligible,21)),('spy',passive)]:
            marks = {}
            ramp(window,bars,targets,21,10,marks=marks)
            row[name] = continuation(window,marks,'2024')
        continued.append(row)
    report['continued'] = continued
    for name in ('keep','spy'):
        print('continued',name,[round(median(r[name][k] for r in continued),2)
                                for k in ('net','drawdown')])
    print('continued wins',sum(r['keep']['net']>r['spy']['net'] for r in continued))
    path = directory/('retention-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False)
    print(path)


if __name__=='__main__':
    main()
