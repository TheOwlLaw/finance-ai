"""Daily risk and dependence on the best 21-session tilt in each schedule."""
from math import isclose
from statistics import median

from analysis.downside_leadership import delayed, panel, replay


def path(days, prices, picks, bps):
    if not picks or len(days) != 21*len(picks) or not 0 <= bps < 10000:
        raise ValueError("Invalid path")
    fee = bps/10000
    peak = wealth = 1.0
    drawdown = 0.0
    for i, day in enumerate(days):
        symbol = picks[i//21]
        if i == 0 or symbol != prev:
            if i:
                wealth = shares * prices[prev][day]["o"] * (1-fee)
            shares = wealth / ((1+fee) * prices[symbol][day]["o"])
        wealth = shares * prices[symbol][day]["c"]
        if i == len(days)-1:
            wealth *= 1-fee
        peak = max(peak, wealth)
        drawdown = min(drawdown, wealth/peak-1)
        prev = symbol
    return wealth-1, drawdown


def stress(days, prices, start, end, offset, bps):
    row = replay(days, prices, start, end, offset, bps, selector=delayed)
    window = [d for d in days if row["start"] <= d <= row["end"]]
    picks = row["picks"]
    actual, dd = path(window, prices, picks, bps)
    spy, spy_dd = path(window, prices, ["SPY"]*len(picks), bps)
    if not all(isclose(a, b, abs_tol=1e-10) for a, b in ((actual,row["rule"]), (spy,row["spy"]))):
        raise ValueError("Daily and block accounting disagree")
    worst = actual
    removed = None
    for j, pick in enumerate(picks):
        if pick == "QQQ":
            altered = picks[:j] + ["SPY"] + picks[j+1:]
            value, _ = path(window, prices, altered, bps)
            if value < worst:
                worst, removed = value, window[21*j]
    return dict(dd=dd, spy_dd=spy_dd, gap=actual-spy, stressed=worst-spy, removed=removed)


if __name__ == "__main__":
    days, prices, _ = panel()
    for start, end in (("2017", "2024"), ("2024", "2027"), ("2017", "2027")):
        for cost in (10, 30):
            rows = [stress(days, prices, start, end, i, cost) for i in range(21)]
            print(start, end, cost, {k: round(100*median(r[k] for r in rows), 2)
                  for k in ("dd", "spy_dd", "gap", "stressed")},
                  "still ahead", sum(r["stressed"] > 0 for r in rows),
                  "deeper losses", sum(r["dd"] < r["spy_dd"]-1e-10 for r in rows),
                  "worst drawdown", round(100*min(r["dd"] for r in rows), 2))
