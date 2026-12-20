"""Historical context for the DBC-only positive momentum reading."""
from pathlib import Path
from statistics import median

from analysis.expiry_veto import panel, read, choose_target
from finance_ai.afternoon_breadth import load
from finance_ai.strategy_experiment import normalize_bars


def regime(history, strategy):
    if choose_target(history, strategy) != "DBC":
        return None
    positive = {s for s, values in history.items() if values[-1] > values[0]}
    if positive == {"DBC"}:
        return "sole positive"
    return "SPY positive" if "SPY" in positive else "other peers positive"


def events(days, bars, strategy, horizon=21):
    if horizon < 1 or sorted(set(days)) != days:
        raise ValueError("Invalid horizon or sessions")
    n = strategy["lookback"]
    for i in range(n, len(days) - horizon - 1):
        history = {s: [bars[s][d]["c"] for d in days[i-n:i+1]] for s in strategy["symbols"]}
        label = regime(history, strategy)
        if label:
            start, end = days[i+1], days[i+1+horizon]
            moves = {s: bars[s][end]["o"] / bars[s][start]["o"] for s in ("DBC", "SPY")}
            yield label, start, end, moves


def nonoverlapping(rows):
    until = ""
    for row in rows:
        if row[1] >= until:
            yield row
            until = row[2]


def summarize(rows, cost=10):
    if not rows:
        return "no completed windows"
    def net(gross, bp):
        return gross * (10000 - bp) / (10000 + bp)
    gaps = [100 * (net(m["DBC"], cost) - net(m["SPY"], 10)) for _, _, _, m in rows]
    return len(rows), sum(x > 0 for x in gaps), round(median(gaps), 3), round(min(gaps), 3)


def main():
    strategy = read("config/paper_trial_v1.json")["strategy"]
    recent = load(Path("research_runs/roll-20261218.json"))
    dates, data = normalize_bars(recent["raw"], strategy["symbols"], "SPY")
    if dates != recent["days"] or strategy != recent["strategy"]:
        raise ValueError("Unexpected signal inputs")
    current = regime({s: [data[s][d]["c"] for d in dates[-strategy["lookback"]-1:]]
                      for s in strategy["symbols"]}, strategy)
    days, bars, checksum = panel(Path("research_runs/dollar-filter-v1"), strategy["symbols"])
    print(dates[-1], current, days[0], days[-1], checksum)
    full = list(events(days, bars, strategy))
    for label in [current, "SPY nonpositive", "all DBC"]:
        rows = [r for r in full if label == "all DBC" or r[0] == label or
                (label == "SPY nonpositive" and r[0] != "SPY positive")]
        sample = list(nonoverlapping(rows))
        print(label, len(rows), summarize(sample), summarize(sample, 30))
        print("All overlapping", summarize(rows), summarize(rows, 30))
        offsets = [summarize(list(nonoverlapping(rows[k:]))) for k in range(min(21, len(rows)))]
        if offsets:
            print("Median range", min(x[2] for x in offsets), max(x[2] for x in offsets))
        if label == current:
            for row in sample:
                print(row[1:3], summarize([row]))


if __name__ == "__main__":
    main()
