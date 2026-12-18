"""Assess concentration of the close-execution replay. No trading rules."""
from collections import Counter
from math import log, log1p, isclose
from statistics import fmean, median
from .overnight_rank import leader, replay


def decompose(days, prices, strategy, offset, bps):
    n = strategy['lookback']
    starts = range(n+offset, len(days)-2, strategy['rebalance_sessions'])
    if not starts:
        raise ValueError('No holding periods')
    spans = []
    direction = Counter()
    assets = Counter()
    for i in starts:
        pick = leader({s:prices[s][days[i]]['c']/prices[s][days[i-n]]['c']
                       for s in strategy['symbols']})
        a = days[i+1]
        b = days[i+1+starts.step] if i+starts.step in starts else days[-1]

        def growth(symbol):
            return log(prices[symbol][b]['c']/prices[symbol][a]['c']) if symbol else 0.

        spy = growth('SPY')
        gap = growth(pick)-spy
        direction['up' if spy>0 else 'down_or_flat'] += gap
        assets[pick or 'cash'] += gap
        if spans and spans[-1]['pick']==pick:
            spans[-1]['end'] = b
            spans[-1]['gap'] += gap
        else:
            spans.append(dict(pick=pick,start=a,end=b,gap=gap))
    rate = bps/10000
    cost = (sum(r['pick'] is not None for r in spans)-1)*(log1p(-rate)-log1p(rate))
    net = sum(assets.values())+cost
    reference = replay(days,prices,strategy,offset,bps)
    if not isclose(net,log1p(reference['frozen'])-log1p(reference['spy']),abs_tol=1e-10):
        raise ValueError('Mismatch with close-execution replay')
    best = max(spans,key=lambda r:r['gap'])
    return dict(net=net,cost=cost,assets=assets,direction=direction,best=best,
                without_best=net-max(0,best['gap']),without_dbc=net-assets['DBC'],spans=spans)


def main():
    from .breadth_credit import load_panel
    _,_,_,strategy,days,prices,_ = load_panel()
    start = next(i for i,d in enumerate(days) if d >= '2023-01-01')
    for sample in (days,days[len(days)//2:],days[start-strategy['lookback']-1:]):
        for cost in (10,30):
            rows = [decompose(sample,prices,strategy,i,cost) for i in range(21)]
            print(sample[127],sample[-1],cost)
            for key in ['net','without_best','without_dbc']:
                print(key,sum(r[key]>0 for r in rows),round(100*median(r[key] for r in rows),2))
            for k in ['direction','assets']:
                print({s:round(100*fmean(r[k][s] for r in rows),2)
                       for s in sorted(set().union(*(r[k] for r in rows)))})
            print('mean costs and net',*[round(100*fmean(r[k] for r in rows),2) for k in ('cost','net')])
            print(Counter(r['best']['pick'] for r in rows))


if __name__ == '__main__':
    main()
