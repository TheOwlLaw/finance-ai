"""Expanding-window test of incremental sector volume information."""
from statistics import fmean

import numpy as np

from .sector_volume import HOLD, classify, episodes, panel


def features(raw, i):
    state = classify(raw, i)
    closes = [r['c'] for r in raw['SPY'][i-49:i+1]]
    return (closes[-1]/closes[-2]-1, closes[-1]/fmean(closes)-1,
            state['up'], int(len(state['strong']) >= 5))


def probability(x, y, current):
    """Ridge logistic regression with an unpenalized intercept and fixed penalty."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(set(y)) == 1:
        return (sum(y)+1)/(len(y)+2)
    center, scale = x.mean(axis=0), x.std(axis=0)
    scale = np.where(scale < 1e-12, 1, scale)
    design = np.column_stack((np.ones(len(y)), (x-center)/scale))
    beta = np.zeros(design.shape[1])
    penalty = np.diag([0.] + [4.] * x.shape[1])
    for _ in range(40):
        p = 1/(1+np.exp(-np.clip(design @ beta, -35, 35)))
        hessian = (design.T * (p*(1-p))) @ design + penalty
        step = np.linalg.solve(hessian, design.T @ (p-y) + penalty @ beta)
        beta -= step
        if np.max(np.abs(step)) < 1e-9:
            break
    else:
        raise ArithmeticError('Logistic fit failed to converge')
    z = np.r_[1., (np.asarray(current)-center)/scale] @ beta
    return float(1/(1+np.exp(-np.clip(z, -35, 35))))


def predict(raw, rows, i):
    settled = [r for r in rows if r['index'] + HOLD <= i]
    if len(settled) < 30:
        raise ValueError('Need 30 settled windows')
    x = [features(raw, r['index']) for r in settled]
    y = [int(r['SPY'] > 0) for r in settled]
    current = features(raw, i)
    return dict(base=(sum(y)+1)/(len(y)+2),
                price=probability([v[:-1] for v in x], y, current[:-1]),
                volume=probability(x, y, current))


def summarize(rows):
    report = {}
    for key in ('base','price','volume'):
        errors = [(r[key]-int(r['SPY']>0))**2 for r in rows]
        held = [r['SPY'] if r[key] >= .5 else 0. for r in rows]
        report[key] = dict(brier=round(fmean(errors),5),
                           invested=sum(r[key]>=.5 for r in rows),
                           mean_pct=round(100*fmean(held),3))
    return report


def sensitivity(days, rows):
    """Drop one year of predictions at a time without changing earlier fits."""
    years = sorted({days[r['index']][:4] for r in rows})
    delta = []
    for year in years:
        kept = [r for r in rows if days[r['index']][:4] != year]
        delta.append(fmean((r['volume']-int(r['SPY']>0))**2 -
                           (r['price']-int(r['SPY']>0))**2 for r in kept))
    return min(delta), max(delta)


def main():
    days, raw = panel()
    for repeat in (False, True):
        rows = episodes(raw, repeat=repeat)
        scored = [dict(r, **predict(raw, rows, r['index'])) for r in rows[30:]]
        print('repeat' if repeat else 'all', days[scored[0]['index']], len(scored),
              'always SPY', round(100*fmean(r['SPY'] for r in scored),3), summarize(scored))
        print('Drop-year Brier differences', sensitivity(days, scored))
        i = len(days)-1
        if classify(raw, i)['rally'] and (not repeat or classify(raw, i-1)['rally']):
            large = [r for r in rows if features(raw, r['index'])[0] >= features(raw,i)[0]]
            print('At least as large', len(large), 'confirmed', sum(r['confirmed'] for r in large))
            if not large:
                print(days[i], 'Outside historical rally range. Withholding probability.')
            else:
                print('Latest context only', days[i], features(raw, i), predict(raw, rows, i))


if __name__ == '__main__':
    main()
