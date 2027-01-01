"""Compare the trailing lead to realized variation of the two top funds."""
from math import isfinite, log, sqrt, fsum
from analysis.trend_rotation import inputs, early, evaluate, risk, choose_target


def signal(history,strategy):
    n = strategy["lookback"]
    names = strategy["symbols"]
    if any(len(history[s])!=n+1 or not all(isfinite(v) and v>0 for v in history[s]) for s in names):
        raise ValueError("Invalid signal history")
    leader = choose_target(history,strategy)
    ranking = sorted(names,key=lambda s:(-history[s][-1]/history[s][0],s))
    first,second = ranking[:2]
    if leader and leader!=first:
        raise ValueError("Ranking mismatch")
    relative = [log(x/y) for x,y in zip(history[first],history[second])]
    changes = [y-x for x,y in zip(relative,relative[1:])]
    gap = fsum(changes)
    variation = sqrt(fsum(x*x for x in changes))
    confirmed = gap>variation
    return dict(rotation=leader,benchmark="SPY",runner=second,
                filtered=leader if confirmed or leader is None else "SPY",
                gap=gap,variation=variation,confirmed=confirmed)


def samples(days,bars,strategy):
    n = strategy["lookback"]
    for i in range(n+1,len(days)-21):
        history = {s:[bars[s][d]["c"] for d in days[i-n-1:i]] for s in strategy["symbols"]}
        pick = signal(history,strategy)
        growth = {s:bars[s][days[i+21]]["o"]/bars[s][days[i]]["o"] for s in history}
        yield days[i][:10],days[i+21][:10],pick,growth


def discrimination(rows):
    from statistics import mean, median
    differences = []
    for offset in range(21):
        groups = {True:[],False:[]}
        for _,_,p,g in rows[offset::21]:
            if p["rotation"] not in (None,"SPY"):
                groups[p["confirmed"]].append(100*(g[p["rotation"]]-g["SPY"])*.999/1.001)
        if all(groups.values()):
            differences.append(mean(groups[True])-mean(groups[False]))
    return dict(paired=len(differences),positive=sum(x>0 for x in differences),
                median=median(differences) if differences else None)


def main():
    reg,days,bars = inputs()
    strategy = reg["strategy"]
    print(days[-1],signal({s:[bars[s][d]["c"] for d in days[-127:]] for s in strategy["symbols"]},strategy))
    prior = early(strategy["symbols"])
    old = list(samples(*prior,strategy))
    recent = list(samples(days,bars,strategy))
    for series,lo,hi in [(old,"2006","2015"),(recent,"2016","2021"),
                          (recent,"2022","2026"),(recent,"2016","2026")]:
        rows = [r for r in series if lo<=r[0][:4]<=r[1][:4]<=hi]
        print(discrimination(rows))
        print(rows[0][0],rows[-1][1],risk(rows,*(prior if series is old else (days,bars))))
        for fee in (10,30):
            print(fee,evaluate(rows,fee))
        if lo=="2022":
            print("Without 2025",evaluate(rows,10,"2025"))


if __name__=="__main__":
    main()
