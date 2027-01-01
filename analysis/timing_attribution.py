"""Attribute historical momentum returns to timing versus asset exposure."""
from collections import Counter
from math import prod
from statistics import median

from analysis.leader_lag import calls, early, recent, read


def compare(window, bars, choices, step, bps):
    n = len(choices)
    if n < 2 or step < 1 or len(window) != n*step or not 0 <= bps < 10000:
        raise ValueError("Need at least two complete blocks and a valid cost")
    dates = window[::step]
    fee = (10000-bps)/(10000+bps)
    weights = Counter(choices)
    def hold(s):
        return bars[s][window[-1]]["c"]/bars[s][window[0]]["o"]*fee if s else 1.
    static = sum(hold(s)*count/n for s,count in weights.items())
    moves = {None: [1.]*n}
    for s in weights:
        if s:
            prices = [bars[s][d]["o"] for d in dates] + [bars[s][window[-1]]["c"]]
            moves[s] = [b/a for a,b in zip(prices, prices[1:])]

    def shifted(k):
        path = choices[k:] + choices[:k]
        buys = sum(s is not None and (i == 0 or path[i-1] != s) for i,s in enumerate(path))
        return prod(moves[s][i] for i,s in enumerate(path))*fee**buys

    actual = shifted(0)
    controls = [shifted(k) for k in range(1,n)]
    return dict(actual=actual-1, spy=hold("SPY")-1, static=static-1,
                shifted=median(controls)-1, above=sum(actual>v+1e-12 for v in controls)/(n-1))


def frozen(window, bars, weights, bps):
    fee = (10000-bps)/(10000+bps)
    return sum(w*(bars[s][window[-1]]["c"]/bars[s][window[0]]["o"]*fee if s else 1.)
               for s,w in weights.items())-1


def main():
    strategy = read("config/paper_trial_v1.json")["strategy"]
    step = strategy["rebalance_sessions"]
    weights = None
    for days,bars in (early(strategy["symbols"]),recent(strategy)):
        picks = {day:s for day,(s,_) in calls(days,bars,strategy) if day >= "2007"}
        grid = list(picks)
        for fee in (0,10,30):
            results = []
            for offset in range(step):
                window = grid[offset:offset+step*((len(grid)-offset)//step)]
                choices = [picks[d] for d in window[::step]]
                results.append(compare(window,bars,choices,step,fee))
                if weights:
                    results[-1]["frozen"] = frozen(window,bars,weights,fee)
            print(grid[0],grid[-1],fee,
                  {k:round(100*median(r[k] for r in results),2) for k in results[0]},
                  {k:sum(r["actual"]>r[k]+1e-12 for r in results) for k in results[0] if k not in ("actual","above")})
            if weights:
                print("frozen beats SPY", sum(r["frozen"]>r["spy"] for r in results))
        if weights is None:
            weights = {s:c/len(grid) for s,c in Counter(picks.values()).items()}
            print(weights)


if __name__ == "__main__":
    main()
