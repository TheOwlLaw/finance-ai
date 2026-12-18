"""Compare volume-weighted and equally weighted price direction over 21 sessions."""
from pathlib import Path
from statistics import median
import json
import math

from .rotation_replay import panel, read, compare, summary
from .strategy_experiment import NY, choose_target, digest
from .timeutils import parse_timestamp


def with_volume(directory, symbols):
    days,bars,inputs = panel(directory,symbols)
    raw = {s:read(directory/'prices'/(s+'.json'))['bars'] for s in symbols}
    if digest(raw)!=inputs:
        raise ValueError('Panel changed')
    for symbol,series in raw.items():
        volumes = {}
        for row in series:
            day = parse_timestamp(row['t']).astimezone(NY).date().isoformat()
            volume = float(row['v'])
            if not math.isfinite(volume) or volume<=0:
                raise ValueError('Invalid volume')
            volumes[day] = dict(c=volume)
        bars['volume/'+symbol] = volumes
    return days,bars,inputs


def balance(history,symbol,weighted):
    prices = history[symbol][-22:]
    weights = history['volume/'+symbol][-21:] if weighted else [1]*21
    if len(prices)!=22 or len(weights)!=21:
        raise ValueError('Incomplete window')
    return sum(w*((b>a)-(b<a)) for a,b,w in zip(prices[:-1],prices[1:],weights,strict=True))/sum(weights)


def selector(weighted):
    def select(history,strategy):
        pick = choose_target(history,strategy)
        if pick and balance(history,pick,weighted)<0:
            return 'SPY'
        return pick
    return select


def main():
    directory = Path('research_runs/dollar-filter-v1')
    strategy = read('config/paper_trial_v1.json')['strategy']
    days,bars,inputs = with_volume(directory,strategy['symbols'])
    history = {s:[series[d]['c'] for d in days] for s,series in bars.items()}
    pick = choose_target(history,strategy)
    current = dict(day=days[-1],pick=pick,weighted=balance(history,pick,True) if pick else None,
                   equal=balance(history,pick,False) if pick else None)
    print(current,flush=True)
    report = dict(current=current,inputs=inputs,strategy=strategy,periods={})
    for start,end in [('2017-01-01',days[-1]),('2017-01-01','2023-12-31'),('2024-01-01',days[-1])]:
        volume,counts = [compare(days,bars,strategy,start,end,selector=selector(w)) for w in (True,False)]
        gaps = [a['challenger']['net']-b['challenger']['net'] for a,b in zip(volume,counts,strict=True)]
        report['periods'][start+'/'+end] = dict(volume=volume,counts=counts)
        print(start,end,summary(volume),'vs counts',sum(g>0 for g in gaps),round(100*median(gaps),2),flush=True)
    path = directory/('volume-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as f:
            json.dump(report,f,indent=2,allow_nan=False)
    print(path)


if __name__=='__main__':
    main()
