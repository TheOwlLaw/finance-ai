"""Retrospective timing diagnostic. Permutations use future counts, never trade them."""
from collections import defaultdict
from random import Random
from statistics import median

from .breadth_credit import load_panel
from .momentum_sensitivity import decisions


def turnover(path):
    return sum(a!=b for a,b in zip([None]+path,path+[None]))


def matched(rows, seed, count=500):
    # Freeze the last (possibly partial) interval. All other spans are 21 sessions.
    groups = defaultdict(list)
    actual = ['SPY' if flag else pick for _,pick,flag in rows]
    for i,(_,pick,_) in enumerate(rows[:-1]):
        if pick not in (None,'SPY'):
            groups[pick].append(i)
    pairs = [(i,j) for idx in groups.values() for i in idx for j in idx if i<j]
    rng = Random(seed)
    yield actual
    if not pairs:
        raise ValueError('no exchangeable intervals')
    # Symmetric proposals including self-loops. These draws are dependent.
    path = actual.copy()
    for step in range(2000+count*100):
        i,j = rng.choice(pairs)
        if path[i]!=path[j]:
            edges = {i,i+1,j,j+1}
            def changes():
                return sum(path[k]!=(path[k-1] if k else None) for k in edges)
            before = changes()
            path[i],path[j] = path[j],path[i]
            if changes()!=before:
                path[i],path[j] = path[j],path[i]
        if step>=2000 and step%100==99:
            yield path.copy()


def gain(rows,path,prices,last,bps):
    units, held = 1.,None
    cost = bps/10000
    for (day,_,_),symbol in zip(rows,path,strict=True):
        if symbol == held:
            continue
        if held:
            units *= prices[held][day]['o']*(1-cost)
        if symbol:
            units /= prices[symbol][day]['o']*(1+cost)
        held = symbol
    return (units*prices[held][last]['c']*(1-cost) if held else units)-1


def main():
    _,_,_,strategy,days,prices,_ = load_panel()
    gaps, ranks, returns, distinct = [],[],[],[]
    for offset in range(21):
        rows = list(decisions(days,prices,strategy,offset))
        paths = list(matched(rows,20261216+offset))
        distinct.append(len({tuple(p) for p in paths[1:]}))
        if any(turnover(p)!=turnover(paths[0]) for p in paths):
            raise ValueError('turnover mismatch')
        actual,*controls = [gain(rows,p,prices,days[-1],10) for p in paths]
        gaps.append(actual-median(controls))
        ranks.append(sum(v<actual for v in controls)/len(controls))
        returns.append(actual)
    print('distinct',min(distinct),max(distinct))
    print('median actual',median(returns),'median paired gap',median(gaps),
          'wins',sum(g>0 for g in gaps),'median fraction beaten',median(ranks),
          'above 95%',sum(x>.95 for x in ranks),'range',min(ranks),max(ranks))


if __name__=='__main__':
    main()
