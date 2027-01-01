"""Conditional range coverage using the original frozen calibration."""
from statistics import median

from analysis.dbc_range import HOLD, early, fit, read, recent, samples
from analysis.dbc_start_bounds import bounds, calls, matches


def selected(days, bars, strategy):
    picks = dict(calls(days, bars, strategy))
    for i, (vol, magnitude) in enumerate(samples(days, bars), HOLD+1):
        day = days[i]
        if picks.get(day, (None,))[0] != "DBC":
            continue
        end = days[i+HOLD-1]
        def growth(s):
            return bars[s][end]["c"]/bars[s][day]["o"]
        yield dict(entry=day, end=end, vol=vol,
                   gap=magnitude if growth("DBC") >= growth("SPY") else -magnitude,
                   setup=matches(days, bars, i, "DBC", HOLD))


def coverage(rows, width):
    if not rows:
        raise ValueError("No selected dates")
    def hit(row):
        return int(abs(row["gap"]) <= width(row["vol"]))
    result = bounds(rows, hit)
    low = sum(r["gap"] < -width(r["vol"]) for r in rows)
    high = sum(r["gap"] > width(r["vol"]) for r in rows)
    return dict(total=len(rows), below=low, above=high, inside=len(rows)-low-high,
                disjoint=result["n"], inside_range=result["wins"])


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    fixed, factor = fit(samples(*early(strategy["symbols"])))
    rows = list(selected(*recent(strategy), strategy))
    for group in (rows, [r for r in rows if r["setup"]]):
        print(group[0]["entry"], group[-1]["entry"])
        print("fixed", coverage(group, lambda vol: fixed))
        print("scaled", coverage(group, lambda vol: vol*factor))
        widths = [r["vol"]*factor for r in group]
        print("median half-width", median(widths), "at or below registered", sum(w<=6.6448 for w in widths))
        def improvement(row):
            def loss(w):
                return 2*w+10*max(0,abs(row["gap"])-w)
            return loss(fixed)-loss(row["vol"]*factor)
        print("fixed minus scaled loss", bounds(group, improvement))
