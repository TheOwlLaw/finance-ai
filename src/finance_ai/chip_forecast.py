"""Expanding ridge forecasts of QQQ minus SPY with settled labels only."""
from functools import lru_cache
from statistics import median

import numpy as np

from .chip_leadership import panel, ROOT, replay, store, digest

PAIRS = (('SOXX','XLK'), ('XLK','SPY'), ('QQQ','SPY'))


def inputs(days, prices, i):
    if i < 63:
        raise ValueError('Short feature history')
    def ratio(a,b,j):
        return prices[a][days[j]]['c']/prices[b][days[j]]['c']
    return [ratio(a,b,i)/ratio(a,b,i-n)-1 for a,b in PAIRS for n in (21,63)]


def excess(days, prices, i):
    def gross(symbol):
        bars = prices[symbol]
        return bars[days[i+22]]['o']/bars[days[i+1]]['o']
    return gross('QQQ')-gross('SPY')


def forecast(days, prices, i, lag=0):
    # Signal after close i. The last training exit is at the open of i.
    if type(lag) is not int or not 0 <= lag < 21:
        raise ValueError('Invalid training lag')
    prior = list(range(i-22-lag,62,-21))
    if len(prior)<36:
        raise ValueError('Need 36 completed blocks')
    x = np.array([inputs(days,prices,j) for j in prior])
    y = np.array([excess(days,prices,j) for j in prior])
    center, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale < 1e-10] = 1
    z = (x-center)/scale
    weights = np.linalg.solve(z.T@z + len(y)*np.eye(z.shape[1]), z.T@(y-y.mean()))
    prediction = float(y.mean()+((inputs(days,prices,i)-center)/scale)@weights)
    if not np.isfinite(prediction):
        raise ValueError('Invalid forecast')
    return dict(day=days[i], lag=lag, n=len(y), prediction=prediction, baseline=float(y.mean()),
                pick='QQQ' if prediction>0 else 'SPY')


def main():
    days,prices,sha = panel()
    predict = lru_cache(None)(lambda i: forecast(days,prices,i))
    def select(days,prices,i):
        row = predict(i)
        return row['pick'],row['prediction']
    report = dict(inputs=sha,latest=predict(len(days)-1),periods={})
    report['sensitivity'] = [forecast(days,prices,len(days)-1,k) for k in range(21)]
    print(report['latest'])
    values = [s['prediction'] for s in report['sensitivity']]
    print('training lag range', min(values),median(values),max(values),sum(v>0 for v in values))
    for start,end,fee in [('2020','2027',10),('2020','2024',10),('2024','2027',10),('2020','2027',30)]:
        paths = [replay(days,prices,start,end,k,fee,selector=select) for k in range(21)]
        scores = [dict(predict(i),actual=excess(days,prices,i)) for i in range(len(days)-22)
                  if start<=days[i+1] and days[i+22]<end]
        mse = {k:sum((s[k]-s['actual'])**2 for s in scores)/len(scores)
               for k in ('prediction','baseline')}
        key = f'{start}/{end}/{fee}'
        report['periods'][key] = dict(paths=paths,scores=scores,mse=mse)
        print(key,len(scores),round(100*(1-mse['prediction']/mse['baseline']),3),
              {k:round(100*median(r[k] for r in paths),2)
               for k in ('rule','spy','qqq','equal','mix','weight','beat_shifts')},
              {k:sum(r['rule']>r[k] for r in paths) for k in ('spy','qqq','equal','mix')})
    path = ROOT/('ridge-'+digest(report)+'.json')
    if not path.exists():
        store(path,report)
    print(path)


if __name__ == '__main__':
    main()
