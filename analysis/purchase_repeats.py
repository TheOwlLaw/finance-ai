"""Compare headline weighting, one ticker per session, and seven-day suppression."""
from collections import defaultdict
from datetime import timedelta
from statistics import mean

from analysis.purchase_window import (Settings, clients, daily_prices, gaps, load, purchase,
                                     reports, sample, stamp, store)
from finance_ai.timeutils import parse_timestamp


def unrestricted(rows, calendar):
    grouped = defaultdict(list)
    for r in rows:
        observed = parse_timestamp(r["observed"])
        published = parse_timestamp(r["published"])
        if not published or observed-published <= timedelta(hours=6):
            continue
        day = next(d for d in calendar if stamp(d,"open") >= observed+timedelta(minutes=15))
        grouped[day["date"]].append(r["symbol"])
    return dict(grouped)


def compare(groups, frozen, scores, offsets=(7,9,11)):
    if set(groups) != set(frozen) or set(scores) != set(groups):
        raise ValueError("Changed sessions")
    result = {}
    for label, baskets in (("headline",groups),
                           ("session",{d:sorted(set(v)) for d,v in groups.items()}),
                           ("seven_days",frozen)):
        daily = {}
        for d, names in baskets.items():
            if not set(names) <= set(groups[d]) or not names:
                raise ValueError("Unmatched ticker")
            if any(not set(offsets) <= scores[d][s].keys() for s in names):
                raise ValueError("Cannot compare on frozen minute grid")
            daily[d] = mean(mean(scores[d][s][i] for s in names) for i in offsets)
        result[label] = dict(count=sum(map(len,baskets.values())),daily=daily,mean_pp=mean(daily.values()))
    return result


def run():
    root, key, source, frozen = sample()
    rows = [r for r in reports(Settings.from_env().database_path,purchase)
            if "2026-12-16" <= r["observed"][:10] < "2026-12-24"]
    groups = unrestricted(rows,source["calendar"])
    prices = {s:daily_prices(v) for s,v in source["raw"].items()}
    scores = {}
    for day in source["calendar"]:
        d = day["date"]
        if d not in groups:
            continue
        minutes = load(root/("window-"+key+"-"+d+".json"))["minutes"]
        missing = sorted(set(groups[d])-set(minutes))
        if missing:
            path = root/("repeats-"+key+"-"+d+".json")
            if not path.exists():
                _, market = clients()
                if market.feed != "sip":
                    raise ValueError("Expected consolidated prices")
                start = stamp(day,"open")+timedelta(minutes=5)
                end = start+timedelta(minutes=10,seconds=-1)
                extra = market.adjusted_minutes_batch(missing,start.isoformat(),end.isoformat())
                gaps(day,missing,{**extra,"SPY":minutes["SPY"]},prices)
                store(path,extra)
            extra = load(path)
            if set(extra) != set(missing):
                raise ValueError("Unexpected supplemental bars")
            minutes.update(extra)
        scores[d] = gaps(day,set(groups[d]),minutes,prices)
    return compare(groups,frozen,scores)


if __name__ == "__main__":
    for name, values in run().items():
        print(name,values)
