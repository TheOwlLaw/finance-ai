"""Use breadth across four equity funds to gate departures from SPY."""
from statistics import median
from math import expm1, isfinite
from analysis.rotation_years import calls, early, panel, read, simulate, contributions

EQUITIES = ("SPY","QQQ","EFA","EEM")


def weak(days,bars,i):
    """Index i is the next open. Only completed sessions enter the signal."""
    if not 64 <= i <= len(days):
        raise ValueError("Need 64 prior closes")
    down = set()
    for s in EQUITIES:
        start,end = (bars[s][days[j]]["c"] for j in (i-64,i-1))
        if not all(isfinite(x) and x>0 for x in (start,end)):
            raise ValueError("Invalid close")
        if end < start:
            down.add(s)
    return "SPY" in down and len(down)>=3


def evaluate(grid,bars,signals,step,fee):
    results = []
    for offset in range(step):
        days = grid[offset:]
        schedule = {d:(signals[d],False) for d in days[::step]}
        books = simulate(days,bars,schedule,fee)
        years = contributions(days,bars,schedule,fee)
        results.append(dict(relative=100*expm1(sum(years.values())),
                            omit_best=100*expm1(sum(years.values())-max(years.values())),
                            drawdown_gain=100*(books["base"]["drawdown"]-books["spy"]["drawdown"]),
                            trades=books["base"]["trades"]))
    return dict(wins=sum(r["relative"]>1e-8 for r in results),
                robust=sum(r["omit_best"]>1e-8 for r in results),
                **{k:round(median(r[k] for r in results),2) for k in results[0]})


def run():
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    for source in (early,panel):
        days,bars = source(strategy["symbols"])
        picks = dict(calls(days,bars,strategy))
        grid = [d for d in picks if d >= "2007"]
        flags = {d:weak(days,bars,i) for i,d in enumerate(days) if d in picks}
        print(grid[0],grid[-1],sum(flags[d] for d in grid),len(grid),weak(days,bars,len(days)))
        for mode in ("leader","cash"):
            signals = {d:((picks[d][0] if mode=="leader" else None) if flags[d] else "SPY") for d in grid}
            for fee in (plan["cost_bps_each_fill"],30):
                print(mode,fee,evaluate(grid,bars,signals,strategy["rebalance_sessions"],fee))


if __name__=="__main__":
    run()
