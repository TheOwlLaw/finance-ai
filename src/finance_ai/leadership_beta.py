"""Compare the registered mix with SPY at matched estimated starting beta."""
from statistics import covariance, variance, median, fmean
from .leadership_mix import measure
from .leadership_rotation import panel


def exposure(days, prices):
    if len(days)!=127 or days!=sorted(set(days)):
        raise ValueError('126 prior daily returns required')
    def changes(s):
        return [prices[s][b]['c']/prices[s][a]['c']-1 for a,b in zip(days,days[1:])]
    spy = changes('SPY')
    if not variance(spy):
        raise ValueError('undefined benchmark beta')
    beta = (1+covariance(changes('QQQ'),spy)/variance(spy))/2
    if beta<=0:
        raise ValueError('positive portfolio beta required')
    return dict(beta=beta, invested=min(1.,1/beta), benchmark=min(1.,beta))


def windows(days,prices,offset=0):
    start = next(i for i,d in enumerate(days) if d>='2017-01-01')
    for i in range(start+offset,len(days)-62,63):
        weights = exposure(days[i-127:i],prices)
        period = days[i:i+63]
        returns = measure(period,prices)['returns']
        a = weights['invested']*returns['control']
        b = weights['benchmark']*returns['SPY']
        yield dict(start=period[0],end=period[-1],**weights,raw=returns['control']-returns['SPY'],
                   matched=a-b,spy=returns['SPY'],portfolio=a,benchmark_return=b)


def describe(rows):
    return dict(n=len(rows),wins=sum(r['matched']>0 for r in rows),
                raw_pp=100*fmean(r['raw'] for r in rows),
                matched_pp=100*fmean(r['matched'] for r in rows),
                median_pp=100*median(r['matched'] for r in rows),
                beta=median(r['beta'] for r in rows))


def omit_year(rows,year):
    return [r for r in rows if not r['start'][:4]<=year<=r['end'][:4]]


def main():
    days,prices,sha = panel()
    print(sha,exposure(days[-127:],prices))
    rows = list(windows(days,prices))
    for group in (rows,[r for r in rows if r['end']<'2023'],[r for r in rows if r['start']>='2023'],
                  [r for r in rows if r['spy']<0]):
        print(group[0]['start'],group[-1]['end'],describe(group))
    schedules = [list(windows(days,prices,i)) for i in range(63)]
    shifts = [describe(group) for group in schedules]
    for year in range(2017,2027):
        gaps = [describe(omit_year(group,str(year)))['matched_pp'] for group in schedules]
        print(year,round(min(gaps),3),round(median(gaps),3),sum(g>0 for g in gaps))
    for field in ('matched_pp','median_pp'):
        values = [s[field] for s in shifts]
        print(field,min(values),median(values),max(values),sum(x>0 for x in values))


if __name__=='__main__':
    main()
