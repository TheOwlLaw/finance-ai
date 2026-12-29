"""Exact sensitivity to choosing nonoverlapping historical DBC trial starts."""
from bisect import bisect_left
from pathlib import Path

from analysis.dbc_trial_paths import paths
from analysis.leader_lag import calls, early, recent, read, signal
from finance_ai.afternoon_breadth import load
from finance_ai.strategy_experiment import normalize_bars


def bounds(rows, metric):
    """Optimize each statistic separately, always maximizing sample size first."""
    ordered = sorted(rows, key=lambda r: r["end"])
    ends = [r["end"] for r in ordered]
    # sample size, min sum, max sum, min wins, max wins
    dp = [(0, 0., 0., 0, 0)]
    for i, row in enumerate(ordered):
        if row["entry"] > row["end"]:
            raise ValueError("Reversed interval")
        n, low, high, few, many = dp[bisect_left(ends, row["entry"], 0, i)]
        value = metric(row)
        win = int(value > 1e-10)
        take = (n+1, low+value, high+value, few+win, many+win)
        skip = dp[-1]
        if take[0] == skip[0]:
            dp.append((take[0], min(take[1], skip[1]), max(take[2], skip[2]),
                       min(take[3], skip[3]), max(take[4], skip[4])))
        else:
            dp.append(max(take, skip))
    n, low, high, few, many = dp[-1]
    if not n:
        return dict(n=0)
    return dict(n=n, mean_pp=(round(low/n, 3), round(high/n, 3)), wins=(few, many))


def matches(days, bars, index, leader, step):
    # Index denotes execution day. Only completed closes are available.
    if index <= step or leader != "DBC":
        return False
    def rising(symbol):
        return bars[symbol][days[index-1]]["c"] > bars[symbol][days[index-step-1]]["c"]
    return (bars["DBC"][days[index-1]]["c"] < bars["DBC"][days[index-step-1]]["c"]
            and rising("SPY"))


if __name__ == "__main__":
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    record = load(Path("research_runs/cross-market-shadow-v1/2026-12-28.json"))
    days, bars = normalize_bars(record["bars"], strategy["symbols"], "SPY")
    current = signal({s: [bars[s][d]["c"] for d in days[-127:]] for s in strategy["symbols"]}, strategy)
    if days[-1] != "2026-12-28" or not matches(
            days, bars, len(days), current[0], strategy["rebalance_sessions"]):
        raise ValueError("Snapshot does not match the DBC setup")
    for days, bars in (early(strategy["symbols"]), recent(strategy)):
        picks = dict(calls(days, bars, strategy))
        grid = [d for d in picks if d >= "2007"]
        eligible = {d for i, d in enumerate(days) if d in picks and
                    matches(days, bars, i, picks[d][0], strategy["rebalance_sessions"])}
        rows = list(paths(grid, bars, picks, plan, include_overlaps=True, eligible=eligible))
        first = list(paths(grid, bars, picks, plan, eligible=eligible))
        print("first eligible", bounds(first, lambda r: r["full_pp"]))
        print(grid[0], grid[-1], len(rows), "eligible starts")
        print("vs SPY", bounds(rows, lambda r: r["full_pp"]))
        print("vs starting with SPY", bounds(rows, lambda r: r["full_pp"]-r["alternative_pp"]))
