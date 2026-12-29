"""Attribute DBC minus SPY over the first holding period, before costs."""
from math import isfinite
from statistics import mean

from analysis.dbc_start_bounds import bounds, matches
from analysis.leader_lag import calls, early, recent, read


def split(window, bars):
    def price(symbol, day, key):
        value = float(bars[symbol][day][key])
        if not isfinite(value) or value <= 0:
            raise ValueError("Invalid adjusted price")
        return value

    def components(symbol):
        previous = price(symbol, window[0], "c")
        entry = price(symbol, window[1], "o")
        overnight = intraday = 0.
        for day in window[1:]:
            opening = price(symbol, day, "o")
            close = price(symbol, day, "c")
            if day != window[1]:
                overnight += opening-previous
            intraday += close-opening
            previous = close
        return dict(before=100*(entry/price(symbol,window[0],"c")-1),
                    overnight=100*overnight/entry, intraday=100*intraday/entry,
                    held=100*(previous/entry-1))

    if len(window)<2 or list(window)!=sorted(set(window)):
        raise ValueError("Expected prior session and ordered holding days")
    a,b = components("DBC"),components("SPY")
    return {key:a[key]-b[key] for key in a}


def periods(days,bars,strategy,overlap=False):
    step = strategy["rebalance_sessions"]
    picks = dict(calls(days,bars,strategy))
    free = 0
    for i,day in enumerate(days):
        if day < "2007" or i<free or i+step>len(days) or day not in picks:
            continue
        if matches(days,bars,i,picks[day][0],step):
            yield dict(entry=day,end=days[i+step-1],**split(days[i-1:i+step],bars))
            if not overlap:
                free = i+step


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for days,bars in (early(strategy["symbols"]),recent(strategy)):
        rows = list(periods(days,bars,strategy))
        candidates = list(periods(days,bars,strategy,True))
        print(days[0],days[-1],len(rows))
        for key in ("before","overnight","intraday","held"):
            values = [r[key] for r in rows]
            if values:
                print(key,round(mean(values),3),sum(v>0 for v in values),
                      bounds(candidates,lambda r:r[key]))
