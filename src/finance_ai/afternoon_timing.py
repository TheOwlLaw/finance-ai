from itertools import combinations
from math import comb, fsum
from statistics import fmean


def timing(rows):
    """Rank observed timing against assignments with identical fund counts."""
    valid = [r for r in rows if r['status']=='measured']
    if not valid:
        return None
    if len(valid)>20:
        raise ValueError('Use at most 20 sessions for enumeration')
    spreads = [r['returns']['QQQ']-r['returns']['RSP'] for r in valid]
    selected = [i for i,r in enumerate(valid) if r['target']=='QQQ']
    n,k = len(valid),len(selected)
    observed = fsum(spreads[i] for i in selected)
    count = sum(fsum(spreads[i] for i in indices)>=observed-1e-12
                for indices in combinations(range(n),k))
    return dict(qqq=k,rsp=n-k,assignments=comb(n,k),as_good=count,
                timing_bps=round(10000*(observed-k*fmean(spreads))/n,3))


if __name__=='__main__':
    from .afternoon_history import ROOT, load
    rows = [load(p) for p in sorted(ROOT.glob('????-??-??.json'))]
    if len(rows)!=20:
        raise ValueError('Incomplete archive')
    print(timing(rows))
