"""Measure SPY versus DBC only when the momentum rule would buy DBC."""
from statistics import fmean, median

from analysis.dbc_start_bounds import bounds
from analysis.dbc_volume import balance, calls, panels, read


def cases(days, bars, vol, strategy):
    leaders = dict(calls(days,bars,strategy))
    for i in range(max(22,strategy["lookback"]+1),len(days)-20):
        day = days[i]
        if day < "2007" or leaders[day][0] != "DBC":
            continue
        equal, weighted = balance(days[i-22:i],bars["DBC"],vol)
        end = days[i+20]
        def growth(symbol):
            return bars[symbol][end]["c"]/bars[symbol][day]["o"]
        yield dict(entry=day, end=end, votes=(equal<0,weighted<0),
                   gap=100*(growth("SPY")-growth("DBC"))*.999/1.001)


def diagnostic(rows):
    # Choose dates before scoring. Never reselect after omitting the best hold.
    chosen = []
    for row in sorted(rows,key=lambda r:r["entry"]):
        if not chosen or row["entry"] > chosen[-1]["end"]:
            chosen.append(row)
    if not chosen:
        return dict(n=0)
    gaps = sorted(r["gap"] for r in chosen)
    return dict(starts=len(rows), wins=sum(x>0 for x in gaps), mean=round(fmean(gaps),3),
                median=round(median(gaps),3), without_best=round(fmean(gaps[:-1]),3) if len(gaps)>1 else None,
                sensitivity=bounds(rows,lambda r:r["gap"]))


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for days,bars,vol in panels(strategy):
        rows = list(cases(days,bars,vol,strategy))
        print(days[0],days[-1])
        for votes in ((True,True),(True,False),(False,True),(False,False)):
            print(votes,diagnostic([r for r in rows if r["votes"]==votes]))
