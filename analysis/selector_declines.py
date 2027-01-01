"""Compare the selector with passive ETFs over common SPY decline dates."""
from statistics import median
from math import isclose
from analysis.selector_horizon import BLOCKS,calls,early,panel,read,simulate,votes,orders


def episodes(days,prices):
    peak = trough = days[0]
    for day in days[1:]:
        if prices[day]>=prices[peak]:
            if prices[trough]<=.9*prices[peak]:
                yield peak,trough,day
            peak = trough = day
        elif prices[day]<prices[trough]:
            trough = day
    if prices[trough]<=.9*prices[peak]:
        yield peak,trough,None


def curve(days,bars,schedule,bps):
    units,held = 1.,None
    fee = bps/10000
    path = {}
    for day in days:
        if day in schedule:
            new = schedule[day][0]
            if held!=new:
                if held:
                    units *= bars[held][day]["o"]*(1-fee)
                if new:
                    units /= bars[new][day]["o"]*(1+fee)
                held = new
        path[day] = units*bars[held][day]["c"] if held else units
    final = path[days[-1]]*(1-fee if held else 1)
    if not isclose(final,1+simulate(days,bars,schedule,bps)["base"]["net"],rel_tol=1e-10):
        raise ValueError("Terminal wealth mismatch")
    return path


def report(days,bars,strategy,fee=10):
    picks = dict(calls(days,bars,strategy))
    grid = [d for d in picks if d>="2007"]
    daily = dict(votes(grid,bars,picks,21,fee))
    first = BLOCKS*21+20
    paths = []
    for i in range(first,first+21):
        n = len(grid)-i
        paths.append(curve(grid[i:i+n],bars,orders(grid,picks,daily,i,n,21),fee))
    common = sorted(set.intersection(*(set(p) for p in paths)))
    print("Common dates",common[0],common[-1])
    spy,qqq = [{d:bars[s][d]["c"] for d in common} for s in ("SPY","QQQ")]
    for start,end,recovery in episodes(common,spy):
        def change(p,day):
            return 100*(p[day]/p[start]-1)
        outcomes = [change(p,end) for p in paths]
        yield (start,end,recovery,change(spy,end),change(qqq,end),median(outcomes),
               sum(v>change(spy,end)+1e-9 for v in outcomes),
               sum(v>change(qqq,end)+1e-9 for v in outcomes),
               median(change(p,recovery)-change(spy,recovery) for p in paths) if recovery else None)


if __name__=="__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for source in (early,panel):
        for row in report(*source(strategy["symbols"]),strategy):
            print(*(round(v,3) if isinstance(v,float) else v for v in row))
