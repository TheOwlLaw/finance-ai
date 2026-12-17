"""Separate close-to-open and open-to-close momentum without changing fill prices."""
import json
from pathlib import Path

from .rotation_replay import compare, panel, read, summary
from .strategy_experiment import choose_target, digest


def components(days, bars):
    data = dict(bars)
    for symbol,series in bars.items():
        overnight = {days[0]:dict(c=1.)}
        regular = {days[0]:dict(c=1.)}
        for prev,day in zip(days,days[1:]):
            opening = series[day]['o']
            overnight[day] = dict(c=overnight[prev]['c']*(opening/series[prev]['c']))
            regular[day] = dict(c=regular[prev]['c']*(series[day]['c']/opening))
        data['overnight/'+symbol] = overnight
        data['regular/'+symbol] = regular
    return data


def selector(part):
    def select(history,strategy):
        return choose_target({s:history[part+'/'+s] for s in strategy['symbols']},strategy)
    return select


def main():
    directory = Path('research_runs/dollar-filter-v1')
    strategy = read('config/paper_trial_v1.json')['strategy']
    days,bars,inputs = panel(directory,strategy['symbols'])
    data = components(days,bars)
    history = {s:[series[d]['c'] for d in days] for s,series in data.items()}
    n = strategy['lookback']
    current = {k:v[-1]/v[-1-n]-1 for k,v in history.items()}
    report = dict(inputs=inputs,strategy=strategy,day=days[-1],current=current,periods={})
    print(days[-1],choose_target(history,strategy),{k:round(100*v,3) for k,v in current.items() if k.endswith('DBC')})
    for part in ('overnight','regular'):
        select = selector(part)
        print(part,select(history,strategy),flush=True)
        for start,end in [('2017-01-01',days[-1]),('2017-01-01','2023-12-31'),('2024-01-01',days[-1])]:
            rows = compare(days,data,strategy,start,end,selector=select)
            report['periods'][part+'/'+start+'/'+end] = rows
            print(start,end,summary(rows),flush=True)
    path = directory/('session-components-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False,indent=2)
    print(path)


if __name__=='__main__':
    main()
