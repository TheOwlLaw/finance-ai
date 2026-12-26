"""Does persistent two-week weakness against SPY justify skipping a leader?"""
from statistics import median

from finance_ai.momentum_sensitivity import choose_target, load_panel, replay


def weak(history, strategy):
    leader = choose_target(history, strategy)
    if leader in (None, "SPY"):
        return False
    asset, spy = history[leader][-11:], history["SPY"][-11:]
    if len(asset) != 11 or len(spy) != 11:
        raise ValueError("Incomplete two-week window")
    relative = [a/b for a,b in zip(asset, spy)]
    return relative[-1] < relative[0] and sum(b < a for a,b in zip(relative, relative[1:])) > 5


def period(days, prices, strategy, start, stop, cost):
    if strategy["lookback"] != 126 or strategy["rebalance_sessions"] != 21:
        raise ValueError("Unexpected momentum plan")
    first = next(i for i,d in enumerate(days) if d >= start)
    end = sum(d < stop for d in days)
    if first < 127 or end-first < 41:
        raise ValueError("Insufficient observations")
    for offset in range(21):
        entry = first + offset
        count = (end-entry)//21
        window = days[entry-127:entry+21*count]
        result = replay(window, prices, strategy, 0, cost, screen=weak)
        if result["total"] != count:
            raise ValueError("Incomplete blocks")
        yield result


def episodes(days, prices, strategy):
    """Take the first qualifying close, then wait through the full holding period."""
    from finance_ai.fading_leader import outcome
    i = 126
    while i+21 < len(days):
        history = {s:[prices[s][day]["c"] for day in days[i-126:i+1]]
                   for s in strategy["symbols"]}
        if days[i] >= "2017" and weak(history, strategy):
            yield outcome(days, prices, i, choose_target(history, strategy), 10)
            i += 21
        else:
            i += 1


def main():
    _,_,_,strategy,days,prices,_ = load_panel()
    events = list(episodes(days, prices, strategy))
    for label, group in (("all",events), ("recent",[r for r in events if r["day"] >= "2024"]),
                         ("DBC",[r for r in events if r["symbol"] == "DBC"])):
        gaps = [r["leader"]-r["spy"] for r in group]
        if gaps:
            print(label, len(gaps), "leader ahead", sum(g>0 for g in gaps),
                  "median gap pp", round(100*median(gaps), 3))
    for start,stop in (("2017","2024"), ("2024","2027"), ("2017","2027")):
        for cost in (10,30):
            rows = list(period(days, prices, strategy, start, stop, cost))
            print(start,stop,cost,"median switches",median(r["fragile"] for r in rows))
            for control in ("original","spy"):
                gaps = [r["filtered"]-r[control] for r in rows]
                print(control,round(100*median(gaps),3),sum(g>1e-10 for g in gaps))


if __name__ == "__main__":
    main()
