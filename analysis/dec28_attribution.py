"""Separate relative midpoint moves and spread effects on the same quote pairs."""
from statistics import mean
from pathlib import Path
import sys
from analysis.dec28_timing import NAMES, TIMES, compare, snapshot, clients


def components(symbol, first, later):
    ask = compare(symbol, first, later)[2]
    if ask is None:
        return None

    def relative_mid(point):
        def mid(s):
            return (point[s]["bid"] + point[s]["ask"])/2
        return mid(symbol)/mid("SPY")

    midpoint = 10000*(relative_mid(later)/relative_mid(first)-1)
    # Cost of buying SPY first, selling it before switching into the stock.
    switch = 10000*(later[symbol]["ask"] / first[symbol]["ask"]
                    * first["SPY"]["ask"] / later["SPY"]["bid"] - 1)
    return ask, midpoint, ask-midpoint, switch


def summarize(rows):
    valid = [r for r in rows if r is not None]
    if not valid:
        raise ValueError("No synchronized observations")
    return (len(valid), [round(mean(col), 2) for col in zip(*valid)],
            [sum(x<0 for x in col) for col in zip(*valid)],
            sum(a<0 <= m for a,m,_,_ in valid))


def main():
    broker, market = clients()
    days = broker.calendar("2026-11-20", "2026-12-28")
    if len(days) != 25:
        raise ValueError("Unexpected session count")
    if "--dbc" in sys.argv:
        root = Path("research_runs/dec28-dbc-timing")
        root.mkdir(parents=True, exist_ok=True)
        rows = []
        for d in days:
            pair = [snapshot(market, d["date"], t, names=("DBC",), root=root) for t in TIMES[:2]]
            rows.append(components("DBC", *pair))
        for group in (rows[:20], rows[20:], rows):
            print("DBC", len(group), summarize(group))
        return
    panel = []
    for d in days:
        pair = [snapshot(market, d["date"], t) for t in TIMES[:2]]
        panel.append({s: components(s, *pair) for s in NAMES})
    for s in NAMES:
        print(s, summarize([r[s] for r in panel]))
    for group in (panel[:20], panel[20:], panel):
        print(len(group), "sessions", summarize([r[s] for r in group for s in NAMES]))
        # Equal weight per issuer, splitting the Under Armour allocation.
        balanced = []
        for r in group:
            if None not in r.values():
                balanced.append(tuple(sum(v*(.5 if s in ("UA","UAA") else 1)
                                          for s,v in zip(NAMES,col))/4
                                      for col in zip(*(r[s] for s in NAMES))))
        print("balanced", summarize(balanced))


if __name__ == "__main__":
    main()
