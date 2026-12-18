"""Exploratory sector leadership signal with matched exposure and timing checks."""
from pathlib import Path
from statistics import median
from math import prod

from .afternoon_breadth import load, store
from .form4_forward import clients
from .insider_experiment import daily_prices
from .strategy_experiment import digest

ROOT = Path('research_runs/chip-leadership-v1')
FUNDS = ('SOXX','XLK','QQQ','SPY')
FIRST, LAST = '2016-01-04', '2026-12-17'


def panel():
    path = ROOT/'panel.json'
    if not path.exists():
        broker, market = clients()
        days = [r['date'] for r in broker.calendar(FIRST, LAST)]
        raw = market.daily_bars_batch(FUNDS,FIRST,LAST+'T23:59:59Z')
        validate(days,raw)
        ROOT.mkdir(exist_ok=True, parents=True)
        store(path,dict(days=days,raw=raw))
    data = load(path)
    return data['days'],validate(**data),digest(data)


def validate(days, raw):
    prices = {s:daily_prices(raw[s]) for s in FUNDS}
    if days[0]!=FIRST or days[-1]!=LAST or any(sorted(p)!=days for p in prices.values()):
        raise ValueError('Incomplete panel')
    return prices


def signal(days, prices, i):
    if i < 63:
        raise ValueError('Need a full quarter')
    def ratio(day):
        return prices['SOXX'][day]['c']/prices['XLK'][day]['c']
    change = ratio(days[i])/ratio(days[i-63])-1
    return ('QQQ' if change>0 else 'SPY'),change


def net(blocks, picks, bps):
    if not blocks or len(blocks)!=len(picks) or not 0<=bps<10000:
        raise ValueError('Invalid path')
    fee = bps/10000
    trades = 1+sum(a!=b for a,b in zip(picks,picks[1:]))
    return prod(block[s] for block,s in zip(blocks,picks))*((1-fee)/(1+fee))**trades-1


def replay(days, prices, start, end, offset, bps, *, selector=signal):
    indices = [i for i,d in enumerate(days) if start<=d<end][offset:]
    indices = indices[:len(indices)//21*21]
    if not indices or not 0<=offset<21:
        raise ValueError('Incomplete window')
    picks, blocks = [], []
    for j in range(0,len(indices),21):
        i = indices[j]
        picks.append(selector(days,prices,i-1)[0])
        last = j+21 == len(indices)
        exit_day = days[i+20 if last else i+21]
        blocks.append({s:prices[s][exit_day]['c' if last else 'o']/prices[s][days[i]]['o']
                       for s in ('QQQ','SPY')})
    n = len(picks)
    actual = net(blocks,picks,bps)
    shifted = [net(blocks,picks[k:]+picks[:k],bps) for k in range(1,n)]
    q = picks.count('QQQ')/n
    spy,qqq = [net(blocks,[s]*n,bps) for s in ('SPY','QQQ')]
    return dict(start=days[indices[0]],end=days[indices[-1]],blocks=n,weight=q,
                rule=actual,spy=spy,qqq=qqq,equal=(qqq+spy)/2,mix=q*qqq+(1-q)*spy,
                shifted=median(shifted) if shifted else None,
                beat_shifts=sum(actual>v for v in shifted)/len(shifted) if shifted else None,
                picks=picks)


def main():
    days,prices,sha = panel()
    report = dict(inputs=sha,latest=signal(days,prices,len(days)-1),periods={})
    for start,end,bps in [('2017','2027',10),('2017','2024',10),('2024','2027',10),('2017','2027',30)]:
        rows = [replay(days,prices,start,end,i,bps) for i in range(21)]
        key = f'{start}/{end}/{bps}'
        report['periods'][key] = rows
        print(key,{k:round(100*median(r[k] for r in rows),2)
                   for k in ('rule','spy','qqq','equal','mix','shifted','beat_shifts','weight')},
              {k:sum(r['rule']>r[k] for r in rows) for k in ('spy','qqq','equal','mix','shifted')})
    path = ROOT/(digest(report)+'.json')
    if not path.exists():
        store(path,report)
    print(path)


if __name__=='__main__':
    main()
