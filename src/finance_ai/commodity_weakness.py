"""Does broad commodity weakness justify replacing a DBC selection with SPY?"""
import json
from pathlib import Path
from statistics import median

from .breadth_credit import independent_starts
from .rotation_replay import compare, panel, read, summary
from .strategy_experiment import choose_target, digest

PROXIES = ('USO','DBA','DBB')


def substitute(history, strategy):
    target = choose_target(history, strategy)
    if target == 'DBC' and all(history[s][-1] < history[s][-22] for s in PROXIES):
        return 'SPY'
    return target


def windows(days, bars, strategy):
    selected = []
    symbols = strategy['symbols'] + list(PROXIES)
    for i in range(strategy['lookback'],len(days)-21):
        if days[i+1] < '2017-01-01':
            continue
        history = {s:[bars[s][d]['c'] for d in days[i-strategy['lookback']:i+1]] for s in symbols}
        if choose_target(history,strategy)=='DBC' and substitute(history,strategy)=='SPY':
            selected.append(i)
    rows = []
    for i in independent_starts(selected):
        first, last = days[i+1], days[i+21]
        def net(symbol):
            return bars[symbol][last]['c']*.999/(bars[symbol][first]['o']*1.001)-1
        rows.append(dict(signal=days[i], entry=first, exit=last, spy=net('SPY'), dbc=net('DBC')))
    return [days[i] for i in selected], rows


def main():
    directory = Path('research_runs')/read('config/breadth_credit_v1.json')['id']
    strategy = read('config/paper_trial_v1.json')['strategy']
    days,bars,inputs = panel(directory,strategy['symbols']+list(PROXIES))
    hits,rows = windows(days,bars,strategy)
    report = dict(inputs=inputs,strategy=strategy,rule='commodity-weakness-v1',proxies=PROXIES,
                  matches=hits,windows=rows,periods={})
    gaps = [r['spy']-r['dbc'] for r in rows]
    print(len(hits),len(rows),sum(g>0 for g in gaps),median(gaps) if gaps else None)
    for r in rows:
        print(r['signal'],round(100*(r['spy']-r['dbc']),2))
    for start,end in [('2017-01-01',days[-1]),('2017-01-01','2023-12-31'),('2024-01-01',days[-1])]:
        results = compare(days,bars,strategy,start,end,selector=substitute)
        report['periods'][start+'/'+end] = results
        print(start,end,summary(results),sum(r['challenger']['decisions']!=r['momentum']['decisions'] for r in results))
    path = directory/('commodity-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False,indent=2)
    print(path)


if __name__=='__main__':
    main()
