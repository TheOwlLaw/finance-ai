"""Check redundancy among three proposed reasons to switch a momentum pick to SPY."""
from itertools import combinations
import json
from pathlib import Path
from statistics import median

from .dollar_attribution import observations
from .strategy_experiment import digest, choose_target
from .dollar_filter import EXPOSED
from .rotation_replay import compare, summary
from .volume_confirmation import balance, read, with_volume

SIGNALS = ('rising','down_days','down_volume')


def decorate(rows, days, bars):
    enriched = []
    for row in rows:
        i,s = row['index'],row['pick']
        if i<21 or days[i]!=row['signal']:
            raise ValueError('Misaligned signal history')
        history = {k:[bars[k][d]['c'] for d in days[i-21:i+1]] for k in (s,'volume/'+s)}
        enriched.append(dict(row,down_days=balance(history,s,False)<0,
                             down_volume=balance(history,s,True)<0))
    return enriched


def association(rows,a,b):
    both = sum(r[a] and r[b] for r in rows)
    either = sum(r[a] or r[b] for r in rows)
    return dict(both=both,either=either,only_one=either-both,
                overlap=round(both/either,3) if either else None)


def summarize(rows):
    spaced = []
    for row in rows:
        if not spaced or row['index']-spaced[-1]['index']>=21:
            spaced.append(row)
    gaps = [r['gap_pp'] for r in spaced]
    return dict(n=len(gaps),wins=sum(g>0 for g in gaps),
                median_pp=round(median(gaps),3) if gaps else None,
                dates=[r['signal'] for r in spaced])


def review(rows):
    joint = [r for r in rows if all(r[s] for s in SIGNALS)]
    pairs = {a+'/'+b:association(rows,a,b) for a,b in combinations(SIGNALS,2)}
    return dict(eligible=len(rows),pairs=pairs,all_three=summarize(joint),
                dollar_only_rule=summarize([r for r in rows if r['rising']]),
                majority=summarize([r for r in rows if sum(r[s] for s in SIGNALS)>=2]))


def majority(history,strategy,*,dollar=None):
    pick = choose_target(history,strategy)
    if pick not in EXPOSED:
        return pick
    if dollar is None:
        dollar = history['UUP'][-1]>history['UUP'][-22]
    votes = (dollar,balance(history,pick,False)<0,
             balance(history,pick,True)<0)
    return 'SPY' if sum(votes)>=2 else pick


def main():
    directory = Path('research_runs/dollar-filter-v1')
    strategy = read('config/paper_trial_v1.json')['strategy']
    days,bars,inputs = with_volume(directory,strategy['symbols']+['UUP'])
    rows = decorate(observations(days,bars,strategy),days,bars)
    report = dict(inputs=inputs,strategy=strategy,results={})
    for symbol in ('all','DBC'):
        for cutoff in ('2027','2026'):
            key = symbol+' through '+str(int(cutoff)-1)
            group = [r for r in rows if symbol in ('all',r['pick']) and r['exit'][:4]<cutoff]
            result = review(group)
            report['results'][key] = result
            print(key,result['eligible'],result['pairs'])
            for rule in ('all_three','dollar_only_rule','majority'):
                print(rule,{k:v for k,v in result[rule].items() if k!='dates'})
            if symbol=='DBC':
                print(result['all_three']['dates'])
    report['portfolio'] = {}
    for start,end in [('2017-01-01',days[-1]),('2017-01-01','2023-12-31'),('2024-01-01',days[-1])]:
        runs = compare(days,bars,strategy,start,end,selector=majority)
        report['portfolio'][start+'/'+end] = runs
        print(start,end,summary(runs))
    path = directory/('overlap-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,indent=2,allow_nan=False)
    print(path)


if __name__=='__main__':
    main()
