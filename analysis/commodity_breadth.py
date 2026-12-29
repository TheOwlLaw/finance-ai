"""Exploratory commodity breadth. Adjusted SIP prices, no orders."""
from math import isfinite
from statistics import mean, median
from pathlib import Path
from finance_ai.afternoon_breadth import load

PEERS = ("DBA","DBB","GLD","USO")
ALL = ("DBC","SPY",*PEERS)


def panel(raw, names=ALL):
    result = {}
    for s in names:
        rows = raw[s]
        times = [v["t"] for v in rows]
        if times != sorted(set(times)) or not all(
                isfinite(v[k]) and v[k]>0 for v in rows for k in ("o","c")):
            raise ValueError("Invalid prices or timestamps")
        result[s] = dict(zip(times, rows))
    return result


def breadth(p, days, i):
    if i < 5:
        raise ValueError("Need five preceding sessions")
    return sum(p[s][days[i]]["c"] > p[s][days[i-5]]["c"] for s in PEERS)


def outcomes(p, days, start, end):
    for i in range(5,len(days)-22):
        if not start <= days[i+1][:10] <= days[i+22][:10] <= end:
            continue
        def growth(s):
            return p[s][days[i+22]]["o"]/p[s][days[i+1]]["o"]
        yield i%21, breadth(p,days,i)>=3, 100*(growth("DBC")*.999/1.001-growth("SPY"))


def summary(rows):
    for strong in (False,True):
        groups = [[v for offset,b,v in rows if b==strong and offset==k] for k in range(21)]
        if not all(groups):
            raise ValueError("Missing schedule")
        values = list(map(mean,groups))
        print(strong, min(map(len,groups)), max(map(len,groups)),
              min(values),median(values),max(values),sum(x>0 for x in values))


def contrast(rows, omitted):
    def avg(label):
        return mean(v for d,b,v in rows if b==label and d[:4]!=omitted)
    return avg(True)-avg(False)


def rotation(data):
    from analysis.dbc_context import read, choose_target
    strategy = read("config/paper_trial_v1.json")["strategy"]
    names = strategy["symbols"]
    raw = data["daily"] | load(Path("research_runs/commodity-breadth/rotation.json"))["daily"]
    p = panel(raw, set(names).union(ALL))
    days = list(p["SPY"])
    if any(list(v)!=days for v in p.values()):
        raise ValueError("Misaligned rotation prices")
    n = strategy["lookback"]
    def target(i):
        return choose_target({s:[p[s][t]["c"] for t in days[i-n:i+1]] for s in names},strategy)
    print("Last target",target(len(days)-1))
    rows = []
    next_i = n
    for i, (_,strong,gap) in enumerate(outcomes(p,days,"2016-01-01","2026-12-28"),5):
        if i>=next_i and target(i)=="DBC":
            rows.append((days[i+1][:10],strong,gap))
            next_i = i+21
    for year in sorted({d[:4] for d,b,v in rows}):
        print(year, round(contrast(rows,year),3))
    for strong in (False,True):
        values = [v for d,b,v in rows if b==strong]
        print(strong,len(values),mean(values) if values else None,
              median(values) if values else None,sum(x>0 for x in values))


def run(data):
    rotation(data)
    p = panel(data["daily"])
    days = list(p["SPY"])
    if any(list(p[s])!=days for s in ALL) or days[-1][:10]!="2026-12-28":
        raise ValueError("Unaligned daily archive")
    print(days[0], days[-1],breadth(p,days,len(days)-1))
    for start,end in [("2010-01-01","2021-12-31"),("2022-01-01","2026-12-28")]:
        summary(list(outcomes(p,days,start,end)))
    m = panel(data["mins"])
    common = sorted(set.intersection(*(set(m[s]) for s in ALL)))
    first = next(t for t in common if t>="2026-12-29T14:35:00Z")
    last = common[-1]
    print(first,last)
    for s in ALL:
        print(s,round(100*(p[s][days[-1]]["c"]/p[s][days[-6]]["c"]-1),3),
              round(100*(m[s][last]["o"]/m[s][first]["o"]-1),3))


if __name__=="__main__":
    run(load(Path("research_runs/commodity-breadth/dec29.json")))
