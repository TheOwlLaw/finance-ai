"""Replay joint overnight moves and test a next-close momentum update."""
from collections import Counter
from statistics import median


def leader(scores):
    best = min(scores, key=lambda s: (-scores[s], s))
    return best if scores[best] > 1 else None


def stress(days, prices, strategy):
    n = strategy['lookback']
    symbols = strategy['symbols']
    if len(days) <= n:
        raise ValueError('Incomplete lookback')
    ratios = {s:prices[s][days[-1]]['c']/prices[s][days[-1-n]]['c'] for s in symbols}
    original = leader(ratios)
    changes = Counter()
    for prev, day in zip(days[:-1], days[1:]):
        updated = {s:ratios[s]*(prices[s][day]['o']/prices[s][prev]['c']) for s in symbols}
        pick = leader(updated)
        if pick != original:
            changes[pick or 'cash'] += 1
    return dict(nights=len(days)-1, changes=dict(changes), leader=original)


def replay(days, prices, strategy, offset, bps):
    n = strategy['lookback']
    step = strategy['rebalance_sessions']
    books = {k:(1.,None) for k in ('frozen','updated','spy')}
    cost = bps/10000
    changes = 0
    for i in range(n+offset,len(days)-2,step):
        day = days[i+1]
        symbols = strategy['symbols']
        base = {s:prices[s][days[i-n]]['c'] for s in symbols}
        frozen = leader({s:prices[s][days[i]]['c']/base[s] for s in symbols})
        updated = leader({s:prices[s][day]['o']/base[s] for s in symbols})
        changes += frozen != updated
        for key, pick in [('frozen',frozen),('updated',updated),('spy','SPY')]:
            units, held = books[key]
            if held == pick:
                continue
            if held:
                units *= prices[held][day]['c']*(1-cost)
            if pick:
                units /= prices[pick][day]['c']*(1+cost)
            books[key] = units,pick
    return dict(changes=changes, **{
        k:(units*prices[s][days[-1]]['c']*(1-cost) if s else units)-1
        for k,(units,s) in books.items()})


if __name__ == '__main__':
    from .breadth_credit import load_panel
    _,_,_,strategy,days,prices,_ = load_panel()
    for cost in (10,30):
        for sample in (days,days[len(days)//2:]):
            rows = [replay(sample,prices,strategy,i,cost) for i in range(21)]
            print(sample[127],sample[-1],cost,median(r['changes'] for r in rows))
            for key in ('frozen','spy'):
                gaps = [r['updated']-r[key] for r in rows]
                print(key,sum(g>0 for g in gaps),round(100*median(gaps),2))
