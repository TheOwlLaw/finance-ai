"""Fixed SPY-only premarket direction versus same-session DBC excess return."""
from statistics import mean, median
from analysis.dbc_premarket import ROOT, MIN, load, index, stamp, relative, FUNDS, isfinite


def observations(saved):
    bars = index(saved["data"])
    days = saved["sessions"]
    for prior, day in zip(days, days[1:]):
        opening = stamp(day, "open")
        close = stamp(prior, "close") - MIN
        cutoff = opening - 21 * MIN
        if any(t not in bars["SPY"] for t in (close, cutoff)):
            continue
        prices = [float(bars["SPY"][t]["c"]) for t in (close, cutoff)]
        if not all(isfinite(v) and v > 0 for v in prices):
            raise ValueError("Invalid SPY close")
        sparse = not any(opening - i * MIN in bars["DBC"] for i in range(21, 31))
        start, end = opening + 5 * MIN, stamp(day, "close") - 10 * MIN
        outcome = None
        if all(t in bars[s] for s in FUNDS for t in (start, end)):
            outcome = relative(bars, start, end, "o")
        yield day["date"], sparse, prices[1] - prices[0], outcome


def describe(paths, sparse_only):
    groups = {-1: [], 1: []}
    seen = set()
    contrasts = []
    eligible = 0
    for path in paths:
        period = {-1: [], 1: []}
        for day, sparse, change, outcome in observations(load(path)):
            if day in seen:
                raise ValueError("Repeated session")
            seen.add(day)
            if (sparse_only and not sparse) or not change:
                continue
            eligible += 1
            if outcome is not None:
                sign = 1 if change > 0 else -1
                groups[sign].append(outcome)
                period[sign].append(outcome)
        if all(period.values()):
            contrasts.append(mean(period[1]) - mean(period[-1]))
    print("sparse only", sparse_only, "eligible", eligible, "SPY up better in",
          sum(v > 0 for v in contrasts), "of", len(contrasts), "periods")
    for sign, values in groups.items():
        if values:
            print(sign, len(values), round(mean(values), 3), round(median(values), 3),
                  sum(v > 0 for v in values))


if __name__ == "__main__":
    for folder in (ROOT, ROOT.with_name("dbc-overnight-unselected")):
        print(folder)
        for sparse in (False, True):
            describe(sorted(folder.glob("*.json")), sparse)
