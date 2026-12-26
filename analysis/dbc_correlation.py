"""Measure DBC leadership outcomes conditional on trailing stock correlation."""
from pathlib import Path
from statistics import correlation

from analysis.dbc_context import events, nonoverlapping, regime, summarize
from analysis.leader_lag import early, read, recent
from finance_ai.afternoon_breadth import load
from finance_ai.strategy_experiment import normalize_bars


def prior_correlation(days, bars, entry):
    if not 64 <= entry <= len(days):
        raise ValueError("Expected 64 completed closes before entry")
    window = days[entry-64:entry]
    if sorted(set(window)) != window:
        raise ValueError("Invalid session sequence")

    def returns(symbol):
        prices = [bars[symbol][d]["c"] for d in window]
        return [b/a - 1 for a, b in zip(prices, prices[1:])]

    return correlation(returns("DBC"), returns("SPY"))


def split(days, bars, rows):
    indices = {d: i for i, d in enumerate(days)}
    groups = {False: [], True: []}
    for row in nonoverlapping(rows):
        groups[prior_correlation(days, bars, indices[row[1]]) > 0].append(row)
    return groups


def association(days, bars, rows):
    """Rank association between prior correlation and next relative return."""
    indices = {d: i for i, d in enumerate(days)}
    sample = list(nonoverlapping(rows))
    x = [prior_correlation(days, bars, indices[r[1]]) for r in sample]
    y = [r[3]["DBC"] - r[3]["SPY"] for r in sample]
    # Python 3.11 lacks ranked correlation. Use average ranks for ties.
    def ranks(values):
        return [sum(v < a for v in values) + (values.count(a)+1)/2 for a in values]

    return correlation(ranks(x), ranks(y))


def main():
    strategy = read("config/paper_trial_v1.json")["strategy"]
    p = load(Path("research_runs/cross-market-shadow-v1/2026-12-24.json"))
    days, bars = normalize_bars(p["bars"], strategy["symbols"], "SPY")
    history = {s: [bars[s][d]["c"] for d in days[-strategy["lookback"]-1:]]
               for s in strategy["symbols"]}
    print(days[-1], regime(history, strategy), prior_correlation(days, bars, len(days)))
    for days, bars in (early(strategy["symbols"]), recent(strategy)):
        rows = list(events(days, bars, strategy, strategy["rebalance_sessions"]))
        print(days[0], days[-1], "rank correlation", association(days, bars, rows))
        for positive, sample in split(days, bars, rows).items():
            print("positive", positive, summarize(sample), summarize(sample, 30))
            variants = [split(days, bars, rows[k:])[positive] for k in range(min(21, len(rows)))]
            medians = [summarize(v)[2] for v in variants if v]
            if medians:
                print("offset median range", min(medians), max(medians), "available", len(medians))


if __name__ == "__main__":
    main()
