"""Historical research. Use rotation only during SPY stress."""
from math import isfinite
from statistics import fmean, pstdev, median
from pathlib import Path

from analysis.leader_lag import calls, early, recent, read, simulate
from finance_ai.afternoon_breadth import load
from finance_ai.strategy_experiment import normalize_bars


def stress(closes):
    if len(closes) != 127 or not all(isfinite(x) and x > 0 for x in closes):
        raise ValueError("Expected 127 valid SPY closes")
    returns = [b/a-1 for a,b in zip(closes, closes[1:])]
    return closes[-1] < fmean(closes[1:]), pstdev(returns[-21:]) > pstdev(returns)


def conditions(days, bars, strategy):
    for i, (d, (leader, _)) in enumerate(calls(days, bars, strategy), 127):
        if days[i] != d:
            raise ValueError("Unexpected entry schedule")
        weak, volatile = stress([bars["SPY"][k]["c"] for k in days[i-127:i]])
        yield d, (leader, weak and volatile, weak, volatile)


def study(grid, bars, picks, cost, rule):
    results = []
    for offset in range(21):
        window = grid[offset:offset+21*((len(grid)-offset)//21)]
        if not window:
            raise ValueError("Missing rotation")
        base = {d:(picks[d][0], False) for d in window[::21]}
        alt = {d:base[d] if picks[d][rule] else ("SPY", False) for d in base}
        ref = simulate(window, bars, base, cost)
        trial = simulate(window, bars, alt, cost)["base"]
        results.append((trial["net"]-ref["spy"]["net"], trial["net"]-ref["base"]["net"],
                        trial["drawdown"]-ref["spy"]["drawdown"]))
    return [round(100*median(c),2) for c in zip(*results)], sum(x[0]>1e-10 for x in results)


def dbc_events(grid, bars, picks):
    # Only the first qualifying day per non-overlapping holding period.
    available = 0
    for i, day in enumerate(grid):
        if i < available or i+21 > len(grid) or picks[day][:2] != ("DBC", True):
            continue
        def growth(symbol):
            return bars[symbol][grid[i+20]]["c"]/bars[symbol][day]["o"]
        yield day, round(100*(growth("DBC")-growth("SPY"))*.999/1.001, 3)
        available = i+21


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for days, bars in (early(strategy["symbols"]), recent(strategy)):
        picks = dict(conditions(days,bars,strategy))
        grid = [d for d in picks if d >= "2007"]
        print(list(dbc_events(grid, bars, picks)))
        for rule, name in enumerate(("both","trend","volatility"),1):
            for cost in (10,30):
                print(grid[0], grid[-1], name, cost, study(grid,bars,picks,cost,rule))
    p = load(Path("research_runs/cross-market-shadow-v1/2026-12-28.json"))
    days, bars = normalize_bars(p["bars"], strategy["symbols"], "SPY")
    print(days[-1], stress([bars["SPY"][d]["c"] for d in days[-127:]]))
