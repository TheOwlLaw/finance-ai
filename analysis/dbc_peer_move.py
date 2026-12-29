"""Rolling commodity peer attribution and next-session check. Research only."""
from pathlib import Path
from statistics import mean, median

import numpy as np

from analysis.commodity_breadth import ALL, panel, load
from analysis.delayed_news import clients, publish


def residual(train, current):
    # Columns are DBC, SPY, then commodity peers. No current-day fit.
    x = np.column_stack((np.ones(len(train)), train[:,2:]))
    beta, _, rank, _ = np.linalg.lstsq(x,train[:,0],rcond=None)
    if rank != x.shape[1]:
        raise ValueError("Collinear peer data")
    scale = np.sqrt(np.sum((train[:,0]-x@beta)**2)/(len(train)-rank))
    if not np.isfinite(scale) or scale < 1e-9:
        raise ValueError("Unusable residual scale")
    expected = beta[0]+current[2:]@beta[1:]
    return float(expected),float((current[0]-expected)/scale)


def study(days, moves):
    for i in range(63,len(days)-1):
        _, z = residual(moves[i-63:i],moves[i])
        yield days[i+1][:10], z, moves[i+1,0]-moves[i+1,1]


def contrast(rows):
    # Weak minus other sessions, with a month-clustered standard error.
    from collections import defaultdict
    groups = [[g for d,z,g in rows if (z<=-1)==weak] for weak in (False,True)]
    centers = list(map(mean,groups))
    influence = defaultdict(float)
    for d,z,g in rows:
        k = int(z<=-1)
        influence[d[:7]] += (2*k-1)*(g-centers[k])/len(groups[k])
    m = len(influence)
    se = (sum(x*x for x in influence.values())*m/(m-1))**.5
    return centers[1]-centers[0],se


def main():
    base = Path("research_runs/commodity-breadth")
    daily = panel(load(base/"dec29.json")["daily"])
    days = list(daily["SPY"])
    if days[-1][:10]!="2026-12-28" or any(list(daily[s])!=days for s in ALL):
        raise ValueError("Daily alignment")
    moves = np.array([[100*(daily[s][t]["c"]/daily[s][t]["o"]-1)
                       for s in ALL] for t in days])
    rows = list(study(days,moves))
    for start,end in [("2016","2022"),("2022","2027")]:
        print("Difference and clustered SE",contrast([r for r in rows if start<=r[0]<end]))
        period = [(z,g) for d,z,g in rows if start<=d<end]
        for label,values in [("all",[g for z,g in period]),
                             ("weak",[g for z,g in period if z<=-1])]:
            print(start,label,len(values),round(mean(values),4),round(median(values),4),
                  sum(v>0 for v in values))
    path = base/"peer-1930.json"
    if not path.exists():
        _,market = clients()
        if market.feed!="sip":
            raise ValueError("Need SIP")
        publish(path,market.adjusted_minutes_batch(ALL,"2026-12-29T14:35:00Z","2026-12-29T19:30:00Z"))
    m = panel(load(path))
    ts = sorted(set.intersection(*(set(m[s]) for s in ALL)))
    first,last = ts[0],ts[-1]
    if first[:15]!="2026-12-29T14:3" or last<"2026-12-29T19:00":
        raise ValueError("Missing paired minutes")
    current = np.array([100*(m[s][last]["o"]/m[s][first]["o"]-1) for s in ALL])
    print(first,last,dict(zip(ALL,current.round(4).tolist())))
    expected,_ = residual(moves[-63:],current)
    print("Partial day estimate",expected,"unexplained pp",current[0]-expected)


if __name__=="__main__":
    main()
