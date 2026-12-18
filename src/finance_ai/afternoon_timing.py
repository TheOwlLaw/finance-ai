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


def rotations(rows):
    """Shift the entire choice sequence, keeping allocation and runs intact."""
    valid = [r for r in rows if r['status'] == 'measured']
    n = len(valid)
    if not n:
        return None
    picks = [r['target'] for r in valid]
    means = [10000 * fmean(r['returns'][picks[(i + offset) % n]]
                           for i, r in enumerate(valid)) for offset in range(n)]
    return dict(sessions=n, qqq=picks.count('QQQ'), mean_bps=round(means[0], 3),
                timing_bps=round(means[0] - fmean(means), 3),
                as_good=sum(x >= means[0] - 1e-9 for x in means),
                stressed_bps=round(means[0] - 2, 3))


if __name__ == '__main__':
    from .afternoon_history import ROOT, load, summarize, verify
    rows = []
    for path in sorted(ROOT.glob('????-??-??.json')):
        row = load(path)
        verify(row, path.stem)
        rows.append(row)
    if len(rows) < 20 or rows[-1]['day'] != '2026-12-16':
        raise ValueError('Incomplete archive')
    print('Original 20', timing(rows[-20:]))
    if len(rows) == 63:
        for sample in (rows[:-20], rows[-20:], rows):
            print(sample[0]['day'], sample[-1]['day'], rotations(sample), summarize(sample)['SPY'])
    elif len(rows) != 20:
        raise ValueError('Incomplete extended archive')
