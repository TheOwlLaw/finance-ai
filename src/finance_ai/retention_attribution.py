"""Decompose terminal excess wealth in SPY units by fund and holding interval."""
from collections import defaultdict
import json
from math import isclose
from pathlib import Path
from statistics import mean

from .leader_retention import carried, signals
from .leadership_ramp import ramp
from .rotation_replay import panel, read
from .strategy_experiment import digest


def attribute(days, bars, picks, count, bps):
    fee = bps / 10000
    terminal = bars['SPY'][days[-1]]['c'] * (1-fee)
    totals = defaultdict(float)
    intervals = []
    for slot in range(count):
        value = 1/count/(1+fee)
        previous = None
        for i in range(slot,len(days),count):
            day = days[i]
            symbol = picks[day]
            spy = bars['SPY'][day]['o']
            if previous and previous != symbol:
                after = value*(1-fee)/(1+fee)
                totals['switches'] += 100*(after-value)*terminal/spy
                value = after
            last = i+count >= len(days)
            end, field = (days[-1],'c') if last else (days[i+count],'o')
            final = value*bars[symbol][end][field]/bars[symbol][day]['o']
            gap = 100*terminal*(final/bars['SPY'][end][field]-value/spy)
            if symbol != 'SPY':
                totals[symbol] += gap
                intervals.append(dict(start=day,end=end,symbol=symbol,held=previous==symbol,pp=gap))
            value, previous = final, symbol
    actual = ramp(days,bars,picks,count,bps)['net']
    reference = ramp(days,bars,dict.fromkeys(days,'SPY'),count,bps)['net']
    if not isclose(sum(totals.values()),actual-reference,abs_tol=1e-8):
        raise ValueError('Attribution did not reconcile')
    return dict(totals=dict(totals),intervals=intervals,gap=actual-reference)


def main():
    directory = Path('research_runs/dollar-filter-v1')
    strategy = read('config/paper_trial_v1.json')['strategy']
    days,bars,inputs = panel(directory,strategy['symbols'])
    entries,eligible = signals(days,bars,strategy)
    report = dict(inputs=inputs,bps=10,count=21,periods={})
    for start,end in [('2017','2023-12-31'),('2024',days[-1]),('2017',days[-1])]:
        period = [d for d in days if start<=d<=end]
        rows = []
        for i in range(21):
            window = period[i:]
            rows.append(attribute(window,bars,carried(window,entries,eligible,21),21,10))
        report['periods'][start+'/'+end] = rows
        keys = sorted(set().union(*(r['totals'] for r in rows)))
        print(start,end,round(mean(r['gap'] for r in rows),3),
              {s:round(mean(r['totals'].get(s,0) for r in rows),3) for s in keys},flush=True)
        if start=='2024':
            buckets = defaultdict(float)
            for r in rows:
                for item in r['intervals']:
                    buckets[item['symbol'],item['start'][:7],item['held']] += item['pp']/len(rows)
            print(sorted(buckets.items(),key=lambda x:x[1])[:5])
    path = directory/('attribution-retained-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False)
    print(path)


if __name__=='__main__':
    main()
