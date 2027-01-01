"""Frozen 80% range for the DBC minus SPY 21-session return gap."""
from math import ceil, sqrt, isfinite
from pathlib import Path
from statistics import fmean, stdev

from analysis.leader_lag import early, recent, read
from finance_ai.afternoon_breadth import load
from finance_ai.strategy_experiment import normalize_bars

HOLD = 21
PAIR = ("DBC", "SPY")


def scale(prior, bars):
    if len(prior) != HOLD+1 or prior != sorted(set(prior)):
        raise ValueError("Need 22 ordered prior closes")
    def relative(a, b):
        dbc, spy = (bars[s][b]["c"]/bars[s][a]["c"] for s in PAIR)
        return 100*(dbc-spy)
    value = sqrt(HOLD)*stdev(relative(a,b) for a,b in zip(prior,prior[1:]))
    if not isfinite(value) or value <= 0:
        raise ValueError("Invalid volatility")
    return value


def samples(days, bars):
    if days != sorted(set(days)):
        raise ValueError("Invalid calendar")
    for i in range(HOLD+1,len(days)-HOLD+1):
        vol = scale(days[i-HOLD-1:i],bars)
        dbc, spy = (bars[s][days[i+HOLD-1]]["c"]/bars[s][days[i]]["o"] for s in PAIR)
        gap = 100*(dbc-spy)*.999/1.001
        if not isfinite(gap):
            raise ValueError("Invalid outcome")
        yield vol, abs(gap)


def fit(rows):
    def quantile(values):
        data = sorted(values)
        return data[ceil(.8*len(data))-1]
    rows = list(rows)
    return quantile(y for x,y in rows), quantile(y/x for x,y in rows)


def metrics(rows, width):
    pairs = [(width(x),y) for x,y in rows]
    return (fmean(y<=w for w,y in pairs), fmean(2*w for w,y in pairs),
            fmean(2*w+10*max(0,y-w) for w,y in pairs))


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    fixed, factor = fit(samples(*early(strategy["symbols"])))
    grid, panel = recent(strategy)
    rows = list(samples(grid, panel))
    constant = lambda x: fixed
    adaptive = lambda x: x*factor
    print("windows",len(rows),"fixed",fixed,"multiplier",factor)
    for model in (constant,adaptive):
        print("coverage, width, score",metrics(rows,model))
    print("lower scores by offset",sum(metrics(rows[i::HOLD],adaptive)[2] <
          metrics(rows[i::HOLD],constant)[2] for i in range(HOLD)))
    for year in sorted({day[:4] for day in grid}):
        subset = [row for i,row in enumerate(rows,HOLD+1) if grid[i][:4] == year]
        if subset:
            print(year, "fixed minus adaptive", metrics(subset,constant)[2]-metrics(subset,adaptive)[2])
    record = load(Path("research_runs/cross-market-shadow-v1/2026-12-28.json"))
    days,bars = normalize_bars(record["bars"],strategy["symbols"],"SPY")
    print(days[-1],"adaptive half-width",adaptive(scale(days[-HOLD-1:],bars)))
