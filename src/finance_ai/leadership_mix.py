"""Fixed allocations, including an exposure control with the same QQQ weight."""
from statistics import median
from .leadership_rotation import panel,FUNDS


def measure(days, prices, bps=10):
    fee = bps/10000
    if not days or days != sorted(set(days)) or not 0<=fee<1:
        raise ValueError('invalid window or cost')
    peak = dict.fromkeys((*FUNDS,'mix','control'),1.)
    drawdown = dict.fromkeys(peak,0.)
    for d in days:
        value = {s: prices[s][d]['c']/prices[s][days[0]]['o']/(1+fee) for s in FUNDS}
        value['mix'] = (value['RSP']+value['QQQ'])/2
        value['control'] = (value['SPY']+value['QQQ'])/2
        for name in peak:
            if d==days[-1]:
                value[name] *= 1-fee
            peak[name] = max(peak[name],value[name])
            drawdown[name] = min(drawdown[name],value[name]/peak[name]-1)
    return dict(returns={k:v-1 for k,v in value.items()},drawdown=drawdown)


def main():
    days,prices,sha = panel()
    print(sha)
    for start,end in [('2017','2023'),('2023','2027'),('2017','2027')]:
        window = [d for d in days if start<=d<end]
        report = measure(window,prices)
        print(window[0],window[-1],{k:{s:round(v*100,2) for s,v in row.items()} for k,row in report.items()})
        blocks = [measure(window[i:i+63],prices)['returns'] for i in range(0,len(window)-62,63)]
        for s in ('SPY','control','QQQ'):
            gaps = [r['mix']-r[s] for r in blocks]
            print(s,len(gaps),sum(x>0 for x in gaps),round(100*median(gaps),3))


if __name__=='__main__':
    main()
