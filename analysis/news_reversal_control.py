"""Exploratory fixed-clock reversal control. No trades or changes to paper rules."""
from pathlib import Path
from statistics import mean, median
from analysis.news_filter_controls import SAMPLES, n


def day_score(day, names, offset, sign):
    t = n.stamp(day["day"], "open") + offset*n.MIN
    picks = missing = unresolved = 0
    total = 0.
    for symbol in names:
        if any(len(day["bars"][key]) < 6 for key in (symbol, "SPY")):
            missing += 1
            continue
        x = n.signal(day["bars"], symbol, t)
        if sign*x <= 0:
            continue
        picks += 1
        result = n.result(day["quotes"], symbol, t, x)
        if result["status"] != "measured":
            unresolved += 1
        else:
            total += result["stock_net_pp"]
    return picks, missing, unresolved, None if unresolved else total/len(names)


def compare(days, names, offset):
    matched = []
    counts = [0]*5
    for day in days:
        a, b = [day_score(day, names, offset, sign) for sign in (-1, 1)]
        for i, count in enumerate((a[0], b[0], a[1], a[2], b[2])):
            counts[i] += count
        if not (a[2] or b[2]):
            matched.append((a[3], b[3]))
    stats = dict(days=len(days), paired=len(matched), laggers=counts[0], leaders=counts[1],
                 missing=counts[2], unresolved_laggers=counts[3], unresolved_leaders=counts[4])
    if matched:
        lag, lead = zip(*matched)
        stats.update(lag_pp=mean(lag), lead_pp=mean(lead), median_lag=median(lag),
                     wins=sum(x>0 for x in lag), losses=sum(x<0 for x in lag))
        if len(lag)>1:
            stats["lag_ex_best"] = (sum(lag)-max(lag))/(len(lag)-1)
    return stats


if __name__ == "__main__":
    for folder, names, offset, pin in SAMPLES:
        days = [n.load(p) for p in sorted(Path(folder).glob("*.json"))]
        if n.digest(days) != pin or len({d["day"]["date"] for d in days}) != len(days):
            raise ValueError("Changed or duplicate sessions")
        print(folder.name, compare(days, names, offset))
