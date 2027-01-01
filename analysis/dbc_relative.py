"""Test switching DBC to SPY when its positive recent gain lags SPY."""
from statistics import mean, median

from analysis.dbc_context import events, nonoverlapping, summarize
from analysis.early_cycles import history
from analysis.expiry_veto import decisions, simulate
from finance_ai.breadth_credit import load_panel


def lagged(days, bars, i):
    if i < 21:
        raise ValueError("Need 21 prior intervals")
    def growth(symbol):
        return bars[symbol][days[i]]["c"] / bars[symbol][days[i-21]]["c"]
    return 1 < growth("DBC") < growth("SPY")


def sensitivity(sample):
    gaps = [100 * (moves["DBC"] - moves["SPY"]) * 9990 / 10010
            for _, _, _, moves in sample]
    if len(gaps) < 2:
        raise ValueError("Need at least two nonoverlapping windows")
    ordered = sorted(gaps)
    return tuple(round(mean(values), 3) for values in (ordered, ordered[:-1], ordered[1:]))


def evaluate(days, bars, strategy, first):
    calls = decisions(days, bars, strategy)
    selected = {d for i, d in enumerate(days) if d >= first and d in calls
                and calls[d][0] == "DBC" and lagged(days, bars, i-1)}
    rows = [r for r in events(days, bars, strategy) if r[1] in selected]
    sample = list(nonoverlapping(rows))
    print("Eligible closes with outcomes", len(rows), "nonoverlapping", summarize(sample),
          "stress", summarize(sample, 30))
    print([(r[1], round((r[3]["DBC"] - r[3]["SPY"])*100, 2)) for r in sample])
    print("Mean, excluding best, excluding worst", sensitivity(sample))
    grid = [d for d in days if d >= first and d in calls]
    for fee in (10, 30):
        gaps, excess, counts = [], [], []
        for offset in range(21):
            window = grid[offset:offset+21*((len(grid)-offset)//21)]
            original = {d: (calls[d][0], False) for d in window[::21]}
            switched = {d: ("SPY", False) if d in selected else v for d, v in original.items()}
            base = simulate(window, bars, original, fee)
            alt = simulate(window, bars, switched, fee)["base"]
            counts.append(len(selected.intersection(original)))
            gaps.append(alt["net"] - base["base"]["net"])
            excess.append(alt["net"] - base["spy"]["net"])
        print(fee, "switches", median(counts), "vs original", round(100*median(gaps), 2),
              "wins", sum(g > 0 for g in gaps), "vs SPY", round(100*median(excess), 2))


if __name__ == "__main__":
    _, _, _, strategy, days, bars, _ = load_panel()
    evaluate(*history(strategy["symbols"]), strategy, "2007")
    evaluate(days, bars, strategy, "2017")
