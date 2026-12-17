"""Equal initial cash per schedule, invested one sleeve per day."""
import json
from pathlib import Path
from statistics import median

from .rotation_replay import panel, read
from .strategy_experiment import digest
from .unanimous_leader import select


def ramp(days, bars, picks, count, bps, *, marks=None):
    if not 1 <= count <= len(days):
        raise ValueError('Need one trading day per sleeve')
    slots = [(None, 1/count)] * count
    peak, drawdown, trades = 1., 0., 0
    fee = bps/10000
    for i, day in enumerate(days):
        slot = i % count
        old, units = slots[slot]
        target = picks[day]
        if old != target:
            if old is not None:
                units *= bars[old][day]['o']*(1-fee)
                trades += 1
            slots[slot] = target, units/(bars[target][day]['o']*(1+fee))
            trades += 1
        value = sum(q if s is None else q*bars[s][day]['c'] for s,q in slots)
        if i == len(days)-1:
            value *= 1-fee
            trades += count
        if marks is not None:
            marks[day] = value
        peak = max(peak, value)
        drawdown = min(drawdown, value/peak-1)
    return dict(net=100*(value-1), drawdown=100*drawdown, trades=trades)


def main():
    directory = Path('research_runs/dollar-filter-v1')
    strategy = read('config/paper_trial_v1.json')['strategy']
    days, bars, inputs = panel(directory, strategy['symbols'])
    picks = {day:select({s:[bars[s][d]['c'] for d in days[i-127:i]] for s in bars},strategy)
             for i,day in enumerate(days) if i>=127}
    passive = dict.fromkeys(days,'SPY')
    report = dict(inputs=inputs, picks=picks, bps=10, count=21, periods={})
    for start, end in [('2017',days[-1]),('2017','2023-12-31'),('2024',days[-1])]:
        period = [d for d in days if start<=d<=end]
        rows = []
        for i in range(21):
            window = period[i:]
            active = ramp(window,bars,picks,21,10)
            spy = ramp(window,bars,passive,21,10)
            gross = ramp(window,bars,picks,21,0)['net'] - ramp(window,bars,passive,21,0)['net']
            rows.append(dict(start=window[0],active=active,spy=spy,gap=active['net']-spy['net'],
                             frictionless_gap=gross))
        report['periods'][start+'/'+end] = rows
        print(start,end,sum(r['gap']>0 for r in rows),round(median(r['gap'] for r in rows),2))
        print('frictionless',sum(r['frictionless_gap']>0 for r in rows),
              round(median(r['frictionless_gap'] for r in rows),2))
        for name in ('active','spy'):
            values = [r[name]['net'] for r in rows]
            print(name,[round(x,2) for x in (min(values),median(values),max(values),
                  median(r[name]['drawdown'] for r in rows),median(r[name]['trades'] for r in rows))])
    path = directory/('ramp-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False)
    print(path)


if __name__=='__main__':
    main()
