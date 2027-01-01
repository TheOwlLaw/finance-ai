"""Walk-forward comparison for the DBC, IEF and SPY disagreement. Research only."""
import json
from math import prod
from pathlib import Path
from statistics import fmean, median, pstdev
import sys

from .breadth_credit import load_panel, read
from .insider_experiment import daily_prices
from .strategy_experiment import digest

ASSETS = ('SPY', 'DBC', 'IEF')


def features(days, prices, sectors, i):
    if i < 49 or len(set(sectors)) != 9:
        raise ValueError('requires 50 closes for nine sectors')
    def change(s, n):
        return prices[s][days[i]]['c'] / prices[s][days[i-n]]['c'] - 1
    above = sum(prices[s][days[i]]['c'] > fmean(prices[s][d]['c'] for d in days[i-49:i+1])
                for s in sectors)
    return (above, sum(change(s, 1) > 0 for s in sectors), change('SPY', 5),
            change('SPY', 21), (1+change('HYG', 21))/(1+change('LQD', 21))-1)


def predict(history, day, point):
    eligible = [r for r in history if r['end'] <= day]
    if len(eligible) < 36 or any(a['end'] > b['day'] for a,b in zip(eligible,eligible[1:])):
        raise ValueError('requires 36 completed nonoverlapping windows')
    scales = [pstdev(col) for col in zip(*(r['point'] for r in eligible))]
    def distance(row):
        return sum(((a-b)/s)**2 for a,b,s in zip(row['point'],point,scales) if s)
    near = sorted(eligible,key=distance)[:12]
    scores = {s:median(r['returns'][s] for r in near) for s in ASSETS}
    return dict(target=max(scores,key=scores.get), medians=scores, neighbors=[r['day'] for r in near])


def replay(days, prices, sectors):
    history, tests = [], []
    for i in range(49,len(days)-21,21):
        point = features(days,prices,sectors,i)
        day, entry, end = days[i], days[i+1], days[i+21]
        call = predict(history,day,point) if len(history)>=36 else None
        returns = {s:prices[s][end]['c']/prices[s][entry]['o']-1 for s in ASSETS}
        history.append(dict(day=day,end=end,point=point,returns=returns))
        if call:
            tests.append(dict(**call,day=day,entry=entry,end=end,returns=returns))
    return history, tests


def continuous(tests, prices, bps):
    # Carry the old asset overnight and switch only at the next open.
    value, switches = 1., 0
    held, start = tests[0]['target'], tests[0]['entry']
    for row in tests[1:]:
        if row['target'] != held:
            value *= prices[held][row['entry']]['o']/prices[held][start]['o']
            held, start = row['target'], row['entry']
            switches += 1
    value *= prices[held][tests[-1]['end']]['c']/prices[held][start]['o']
    return dict(switches=switches, carried=value*((10000-bps)/(10000+bps))**(switches+1)-1)


def score(tests, prices, bps):
    cost = (10000-bps)/(10000+bps)
    net = [cost*(1+r['returns'][r['target']]) for r in tests]
    matched = [1+r['returns']['SPY'] for r in tests]
    passive = prices['SPY'][tests[-1]['end']]['c']/prices['SPY'][tests[0]['entry']]['o']
    return dict(**continuous(tests,prices,bps),windows=len(net),strategy=prod(net)-1,matched_spy=prod(matched)-1,
                passive_spy=passive-1,wins=sum(a>b for a,b in zip(net,matched)))


def main(path):
    archive = read(path)
    p = archive['payload']
    if digest(p) != archive['sha']:
        raise ValueError('forecast digest mismatch')
    directory, _, shadow, _, days, prices, raw = load_panel()
    sectors = shadow['sectors']
    history, tests = replay(days,prices,sectors)
    current = {s:daily_prices(bars) for s,bars in p['bars'].items()}
    day = p['days'][-1]
    if day != p['result']['day'] or day <= days[-1]:
        raise ValueError('expected a later archived forecast')
    point = features(p['days'],current,sectors,len(p['days'])-1)
    report = dict(rule='sector-neighbors-v1',panel=digest(raw),archive=archive['sha'],day=day,
                  point=point,current=predict(history,day,point),tests=tests,
                  scores={str(c):score(tests,prices,c) for c in (10,30)})
    dest = directory/f'neighbors-{digest(report)[:16]}.json'
    dest.write_text(json.dumps(report,indent=2,allow_nan=False))
    print(dest,point,report['current'],report['scores'])


if __name__ == '__main__':
    main(Path(sys.argv[1]))
