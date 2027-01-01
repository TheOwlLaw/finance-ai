"""Test concentration of late purchase reports using archived quotes."""
from collections import defaultdict
from datetime import timedelta
from statistics import mean

from analysis.purchase_window import Settings, baskets, purchase, reports, sample, stamp
from analysis.purchase_quotes import evaluate, snapshot


def balanced(days, omit=None):
    daily = []
    for rows in days.values():
        by_person = defaultdict(list)
        for speaker, gap in rows:
            if speaker != omit:
                by_person[speaker].append(gap)
        if by_person:
            daily.append(mean(mean(v) for v in by_person.values()))
    return len(daily),mean(daily) if daily else None


def run():
    root,key,source,groups = sample()
    rows = [r for r in reports(Settings.from_env().database_path,purchase)
            if "2026-12-16" <= r["observed"][:10] < "2026-12-24"]
    attributed = baskets(rows,source["calendar"],attribution=True)
    if {d:[s for _,s in pairs] for d,pairs in attributed.items()} != groups:
        raise ValueError("Receipt attribution mismatch")
    days = {}
    for day in source["calendar"]:
        d = day["date"]
        if d not in groups:
            continue
        names = sorted(groups[d])
        entry = stamp(day,"open")+timedelta(minutes=7)
        exit_time = stamp(day,"close")-timedelta(seconds=5)
        def point(t):
            if not (root/("quotes-"+key+t.strftime("-%Y%m%d-%H%M%S.json"))).exists():
                raise ValueError("Missing archived quotes")
            return snapshot(root,key,None,names,t)
        first,last = point(entry),point(exit_time)
        def score(symbol):
            value = evaluate([symbol],entry,exit_time,first,last)["gap_pp"]
            if value is None:
                raise ValueError("Unscorable quote")
            return value
        days[d] = [(speaker,score(s)) for speaker,s in attributed[d]]
    print("ticker",mean(mean(v for _,v in items) for items in days.values()))
    print("balanced",balanced(days))
    for person in sorted({p for items in days.values() for p,_ in items}):
        print("omitting",person,balanced(days,person))


if __name__=="__main__":
    run()
