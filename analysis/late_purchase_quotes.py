"""Secondary execution check for prospectively recorded purchases. No orders."""
from collections import defaultdict
from datetime import timedelta
from statistics import mean
from pathlib import Path
from time import sleep
import sys

from analysis.late_purchases import (POLICY, PURCHASE_POLICY, START, checked_time,
    clients, digest, load, parse_timestamp, publish, purchase, reports, schedule,
    select, Settings, stamp, utc_now)
from analysis.purchase_quotes import evaluate, latest, normalize


def replay(names, entry, end, raw):
    def point(key):
        return {s:normalize(raw[key].get(s)) for s in [*names, "SPY"]}
    return evaluate(names,entry,end,point("first"),point("last"))


def weighting(records, sources, entry, end, raw):
    groups = defaultdict(list)
    for r in sources:
        if records.get(r["symbol"]) == digest(r):
            label = r.get("speaker")
            if not label:
                return {}
            groups[label].append(r["symbol"])
    if sorted(s for names in groups.values() for s in names) != sorted(records) or not groups:
        raise ValueError("Ambiguous purchase attribution")
    scores = [replay(names,entry,end,raw)["gap_pp"] for names in groups.values()]
    if None in scores:
        return {}
    return dict(labels=len(groups), unequal_weights=len(set(map(len,groups.values())))>1,
                equal_label_pp=mean(scores))


def comparison(rows):
    paired = [r for r in rows if r.get("status")=="measured" and "equal_label_pp" in r]
    if not paired:
        return None
    return dict(days=len(paired),changed=sum(r["unequal_weights"] for r in paired),
                ticker=mean(r["gap_pp"] for r in paired),
                label=mean(r["equal_label_pp"] for r in paired))


def check(folder, day, lower, cutoff, sources, now, write=False):
    date = day["date"]
    opening = stamp(day,"open")
    close = stamp(day,"close")
    call = load(folder/(date+".call.json"))
    if (call["date"] != date or call["policy"] != POLICY or POLICY != PURCHASE_POLICY
            or not cutoff <= parse_timestamp(call["checked"]) < opening-timedelta(minutes=15)
            or parse_timestamp(call["checked"]) > now
            or call["records"] != select(sources,lower,cutoff)):
        raise ValueError("Unverified registration")
    names = sorted(call["records"])
    if not names:
        return None
    due = close+timedelta(minutes=16)
    entry, end = opening+timedelta(minutes=7), close-timedelta(seconds=5)
    path = folder/(date+".quotes.json")
    if now < due or (not path.exists() and not write):
        return dict(status="pending" if now < due else "due",stocks=len(names))
    if not path.exists():
        broker, market = clients()
        checked = checked_time(broker)
        if checked < due:
            raise ValueError("Session incomplete")
        raw = dict(first=latest(market,entry,names),last=latest(market,end,names))
        publish(path,dict(call=digest(call),checked=checked.isoformat(),raw=raw,
                          result=replay(names,entry,end,raw)))
    saved = load(path)
    if (saved["call"] != digest(call) or not due <= parse_timestamp(saved["checked"]) <= utc_now()
            or replay(names,entry,end,saved["raw"]) != saved["result"]):
        raise ValueError("Quote evidence mismatch")
    result = saved["result"]
    weights = weighting(call["records"],sources,entry,end,saved["raw"]) if result["gap_pp"] is not None else {}
    def reasons(key):
        return ", ".join(f"{s} ({v})" for s,v in sorted(result[key].items()))
    return dict(status="measured" if result["gap_pp"] is not None else "unmeasured",
                stocks=len(names),entered=result["entered"],gap_pp=result["gap_pp"],
                midpoint_pp=result.get("mid_pp"),rejected=reasons("rejected"),
                exit_issues=reasons("exit_issues"),**weights)


def review(root, database, write=False):
    folder = root/"research_runs/late-purchases-v1"
    lower, now, rows, sources = START, utc_now(), [], None
    for day, cutoff in schedule(root):
        if cutoff <= START:
            continue
        start, lower = lower, cutoff
        date = day["date"]
        if now < cutoff or not (folder/(date+".call.json")).exists():
            continue
        try:
            if sources is None:
                sources = reports(database,purchase)
            row = check(folder,day,start,cutoff,sources,now,write)
        except Exception as exc:
            row = dict(status="unverified_"+type(exc).__name__)
        if row:
            rows.append(dict(session=date,**row))
    return rows


if __name__ == "__main__":
    while utc_now() < parse_timestamp("2027-02-04T00:00:00Z"):
        print(utc_now().isoformat(),review(Path.cwd(), Settings.from_env().database_path, True),flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(900)
