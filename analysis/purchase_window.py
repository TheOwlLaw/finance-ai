"""Exploratory receipt-based purchase replay. No forecast or order writes."""
from datetime import timedelta
from math import isfinite
from pathlib import Path
from statistics import mean

from analysis.purchase_delay import (Settings, PURCHASE_POLICY, baskets, clients,
    daily_prices, digest, load, measure, purchase, reports, stamp, store)
from finance_ai.timeutils import parse_timestamp


def gaps(day, names, minutes, prices):
    times = [stamp(day,"open")+timedelta(minutes=i) for i in range(5,15)]
    def growth(s):
        bars = minutes[s]
        seen = [parse_timestamp(b["t"]) for b in bars]
        if not seen or seen != sorted(set(seen)) or not set(seen) <= set(times):
            raise ValueError("Incomplete or mismatched entry window for "+s)
        values = [float(b["o"]) for b in bars]
        close = prices[s][day["date"]]["c"]
        if not all(isfinite(v) and v>0 for v in [close,*values]):
            raise ValueError("Invalid prices")
        return {times.index(t)+5:close/v for t,v in zip(seen,values)}
    spy = growth("SPY")
    return {s:{i:100*(x*.999/1.001-spy[i]) for i,x in growth(s).items() if i in spy}
            for s in names}


def summary(groups, omit=None):
    # Fix the common grid before removing any name.
    common = sorted(set.intersection(*(set(v) for g in groups.values() for v in g.values())))
    if not common:
        raise ValueError("No common entry minute")
    days = {}
    for day, scores in groups.items():
        keep = [v for s,v in scores.items() if s != omit]
        if not keep:
            raise ValueError("Incomplete sample")
        days[day] = [mean(v[i] for v in keep) for i in common]
    fixed = [mean(col) for col in zip(*days.values())]
    return dict(minutes=common, fixed=fixed, daily={d:mean(v) for d,v in days.items()}, average=mean(fixed),
                low=min(fixed), high=max(fixed))


def sample():
    rows = [r for r in reports(Settings.from_env().database_path,purchase)
            if "2026-12-16" <= r["observed"][:10] < "2026-12-24"]
    key = digest([PURCHASE_POLICY,sorted((r["observed"],r["published"],r["symbol"],digest(r["url"])) for r in rows)])
    root = Path("research_runs/purchase-delay")
    source = load(root/(key+".json"))
    if source["key"] != key:
        raise ValueError("Receipt archive mismatch")
    groups = baskets(rows,source["calendar"])
    return root, key, source, groups


def run():
    root, key, source, groups = sample()
    prices = {s:daily_prices(v) for s,v in source["raw"].items()}
    print(measure(groups,prices))
    scores = {}
    for day in source["calendar"]:
        date = day["date"]
        if date not in groups:
            continue
        names = groups[date]
        path = root/("window-"+key+"-"+date+".json")
        if not path.exists():
            start = stamp(day,"open")+timedelta(minutes=5)
            end = start+timedelta(minutes=10,seconds=-1)
            minutes = clients()[1].adjusted_minutes_batch(sorted(names+["SPY"]),start.isoformat(),end.isoformat())
            gaps(day,names,minutes,prices)
            store(path,dict(minutes=minutes))
        scores[date] = gaps(day,names,load(path)["minutes"],prices)
    print(summary(scores))
    print(sorted((summary(scores,s)["average"],s) for day in scores.values() for s in day))


if __name__ == "__main__":
    run()
