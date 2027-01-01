"""Earlier DBC timing check using first prints in fixed five-minute bars."""
from collections import defaultdict
from datetime import datetime
from math import isfinite
from pathlib import Path
from statistics import mean, median

from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.strategy_experiment import NY
from finance_ai.timeutils import parse_timestamp

TIMES = ("09:35", "10:30")
NAMES = ("DBC", "SPY")
ROOT = Path("research_runs/dbc-earlier-five-minute")


def select(raw, days):
    result = {d: {} for d in days}
    for symbol in NAMES:
        for bar in raw[symbol]:
            dt = parse_timestamp(bar["t"]).astimezone(NY)
            day, clock = dt.date().isoformat(), dt.strftime("%H:%M")
            if clock not in TIMES:
                continue
            key = symbol + clock
            price = float(bar["o"])
            if (day not in result or dt.second or dt.microsecond or key in result[day]
                    or not isfinite(price) or price <= 0):
                raise ValueError("Invalid bar")
            result[day][key] = price
    return result


def gap(row):
    if any(s+t not in row for s in NAMES for t in TIMES):
        return None
    def ratio(t):
        return row["DBC"+t]/row["SPY"+t]
    return 10000*(ratio(TIMES[1])/ratio(TIMES[0])-1)


def collect():
    broker, market = clients()
    if market.feed != "sip":
        raise ValueError("Expected SIP")
    ROOT.mkdir(exist_ok=True, parents=True)
    groups = defaultdict(list)
    for d in broker.calendar("2024-01-02", "2026-12-28"):
        groups[d["date"][:7]].append(d["date"])
    panel = {}
    for month, days in groups.items():
        path = ROOT / (month+".json")
        if not path.exists():
            start, end = [datetime.fromisoformat(d+"T"+t).replace(tzinfo=NY).isoformat()
                          for d,t in [(days[0],"09:35"),(days[-1],"10:34:59")]]
            raw = market._adjusted_batch(NAMES, start, end, "5Min")
            store(path, select(raw, days))
        data = load(path)
        if sorted(data) != days:
            raise ValueError("Calendar changed")
        panel.update(data)
    return panel


def overlap(panel):
    from analysis.dec28_attribution import components
    from analysis.dec28_timing import snapshot
    root = Path("research_runs/dec28-dbc-timing")
    pairs = []
    unmatched = []
    for day, row in panel.items():
        if day < "2026-11-20" or gap(row) is None:
            continue
        if not all((root / (day.replace("-", "")+"-"+t.replace(":", "")+".json")).exists()
                   for t in TIMES):
            continue
        points = [snapshot(None, day, t, names=("DBC",), root=root) for t in TIMES]
        quote = components("DBC", *points)
        if quote is not None:
            pairs.append((gap(row), quote[0]))
        else:
            unmatched.append(gap(row))
    if unmatched:
        print('Unsynchronized days, cheaper, mean bp', len(unmatched), sum(v<0 for v in unmatched), round(mean(unmatched),2))
    if pairs:
        print("Matched days, same sign, mean absolute difference in bp",
              len(pairs), sum(a*b>0 for a,b in pairs), round(mean(abs(a-b) for a,b in pairs),2))


def main():
    panel = collect()
    overlap(panel)
    for start,end in [("2024","2025"),("2025","2026"),("2026","2026-11-20"),
                      ("2024","2026-11-20"),("2026-11-20","2027")]:
        values = {d:gap(row) for d,row in panel.items() if start <= d < end}
        valid = [x for x in values.values() if x is not None]
        monthly = defaultdict(list)
        for d,x in values.items():
            if x is not None:
                monthly[d[:7]].append(x)
        print(start,end,len(values),len(valid),sum(x<0 for x in valid),
              round(mean(valid),2),round(median(valid),2),
              sum(mean(m)<0 for m in monthly.values()),len(monthly))


if __name__ == "__main__":
    main()
