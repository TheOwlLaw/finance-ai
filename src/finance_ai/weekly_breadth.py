"""Weekly rebound during zero sector breadth, using common nonoverlapping windows."""
from statistics import median
import json

from .breadth_credit import episodes, independent_starts, load_panel, measure
from .strategy_experiment import digest


def rebounding(i,days,prices):
    if i<5:
        raise ValueError('Need five prior sessions')
    spy = prices['SPY']
    return spy[days[i]]['c'] > spy[days[i-5]]['c']


def summarize(rows):
    result = {}
    for key in ('dbc','ief','momentum','shadow'):
        gaps = [100*(r[key]-r['spy']) for r in rows]
        result[key] = (sum(g>0 for g in gaps),round(median(gaps),3) if gaps else None)
    return result


def main():
    directory, plan, shadow, strategy, days, prices, raw = load_panel()
    weak = episodes(days,prices,shadow['sectors'])['all_zero']
    selected = independent_starts(weak)
    rows = [dict(measure(i,days,prices,raw,shadow,strategy),
                 rebound=rebounding(i,days,prices)) for i in selected]
    report = dict(inputs=digest(raw),plan=plan,shadow=shadow,strategy=strategy,rows=rows)
    for flag in (True,False):
        group = [r for r in rows if r['rebound']==flag]
        print(flag,len(group),summarize(group))
        if flag:
            print([r['day'] for r in group])
    hits = [i for i in weak if rebounding(i,days,prices)]
    sensitivity = [measure(i,days,prices,raw,shadow,strategy) for i in independent_starts(hits)]
    report.update(qualifying_days=len(hits),rebound_first=sensitivity)
    print('Rebound first',len(hits),len(sensitivity),summarize(sensitivity))
    path = directory/('weekly-breadth-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False)
    print(path)


if __name__=='__main__':
    main()
