"""Rank the weaker of overnight and regular-session momentum."""
from pathlib import Path
from statistics import median

from analysis.expiry_veto import decisions, panel, read, simulate
from finance_ai.session_components import components
from finance_ai.strategy_experiment import normalize_bars
from finance_ai.afternoon_breadth import load


def ranking(days, data, strategy, i):
    n = strategy["lookback"]
    if not n <= i < len(days):
        raise ValueError("Incomplete momentum window")
    scores = {}
    for s in strategy["symbols"]:
        legs = []
        for part in ("overnight", "regular"):
            series = data[part + "/" + s]
            legs.append(series[days[i]]["c"] / series[days[i-n]]["c"] - 1)
        scores[s] = tuple(legs)
    best = min(scores, key=lambda s: (-min(scores[s]), s))
    return (best if min(scores[best]) > 1e-12 else None), scores


def main():
    strategy = read("config/paper_trial_v1.json")["strategy"]
    days, bars, checksum = panel(Path("research_runs/dollar-filter-v1"), strategy["symbols"])
    print(checksum)
    data = components(days, bars)
    base = decisions(days, bars, strategy)
    picks = {days[i+1]: (ranking(days, data, strategy, i)[0], None)
             for i in range(strategy["lookback"], len(days)-1)}
    for start, end in [("2017", "2023"), ("2023", "2027"), ("2017", "2027")]:
        sample = [d for d in days if start <= d < end and d in base]
        for cost in (10, 30):
            gaps = []
            for offset in range(21):
                window = sample[offset:]
                old, new = [simulate(window, bars, {d: table[d] for d in window[::21]}, cost)
                            for table in (base, picks)]
                net = new["base"]["net"]
                gaps.append((net-old["base"]["net"], net-old["spy"]["net"],
                             new["base"]["drawdown"]-old["spy"]["drawdown"]))
            print(start, end, cost, [(sum(g > 1e-12 for g in col), round(100*median(col), 2))
                                     for col in zip(*gaps)])
    archive = load(Path("research_runs/roll-20261218.json"))
    days, bars = normalize_bars(archive["raw"], strategy["symbols"], "SPY")
    if days != archive["days"] or days[-1] != "2026-12-18" or strategy != archive["strategy"]:
        raise ValueError("Unexpected Friday sample")
    pick, scores = ranking(days, components(days, bars), strategy, len(days)-1)
    print(days[-1], pick, scores["DBC"])


if __name__ == "__main__":
    main()
