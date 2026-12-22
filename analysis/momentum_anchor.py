"""Sensitivity to a single historical starting close versus a median starting price."""
import json
from collections import Counter
from pathlib import Path
from statistics import median

from analysis.momentum_neighbors import history, replay


def winner(scores):
    best = min(scores, key=lambda s: (-scores[s], s))
    return best if scores[best] > 0 else None


def diagnostic(days, bars, strategy):
    n, width = strategy["lookback"], strategy["rebalance_sessions"]
    if len(days) <= n+width or n <= width:
        raise ValueError("Need complete prior closes")
    ratios = {s: [bars[s][days[-1]]["c"]/bars[s][days[-1-k]]["c"]-1
                  for k in range(n-width, n+width+1)] for s in strategy["symbols"]}
    votes = [winner(dict(zip(ratios, values))) for values in zip(*ratios.values())]
    typical = {s: median(series) for s, series in ratios.items()}
    return votes[width], winner(typical), typical, Counter(votes)


def schedule(days, bars, strategy):
    for i in range(strategy["lookback"]+strategy["rebalance_sessions"], len(days)-1):
        original, smooth, _, votes = diagnostic(days[:i+1], bars, strategy)
        switch = "DBC" if votes["DBC"] * 2 > sum(votes.values()) else "SPY"
        yield days[i+1], original, smooth, switch


def main():
    strategy = json.loads(Path("config/paper_trial_v1.json").read_bytes())["strategy"]
    days, bars = history(strategy)
    print(days[-1], diagnostic(days, bars, strategy))
    rows = list(schedule(days, bars, strategy))
    step = strategy["rebalance_sessions"]
    for cost in (.001, .005):
        for year in ["all", *map(str, range(2018, 2027))]:
            selected = [r for r in rows if r[0] >= "2018" and (year == "all" or r[0].startswith(year))]
            last = selected[-1][0]
            books = [replay(selected[i::step], bars, last, cost) for i in range(step)]
            print(cost, year, "median returns", [round(100*(median(b[i] for b in books)-1), 2)
                                               for i in (1, 2, 3, 4)],
                  "beats original", sum(b[2]>b[1] for b in books),
                  "smooth beats SPY", sum(b[2]>b[4] for b in books),
                  "switch beats SPY", sum(b[3]>b[4]+1e-10 for b in books),
                  "switch trails SPY", sum(b[3]<b[4]-1e-10 for b in books))


if __name__ == "__main__":
    main()
