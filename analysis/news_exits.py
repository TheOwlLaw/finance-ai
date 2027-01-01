"""Fixed, paired holding period comparison. No broker orders."""
from pathlib import Path
from statistics import mean
from time import sleep
from analysis.news_break_even import n, NAMES, BASE, archive, measure
from analysis.news_remaining import ROOT

PIN = "7a9ca101380a2e2952f2ea34376873f81ace9624af28e0133d56be98fdf88d00"
FOLDER = n.ROOT/"exit-comparison"


def compare(symbol,entry,short,long,raw):
    if not entry<short<long:
        raise ValueError("Invalid horizon")
    gaps = {}
    for label,at in (("short",short),("long",long)):
        result = n.replay([symbol],entry,at,dict(first=raw["entry"],last=raw[label]))
        if not result["entered"] or result["gap_pp"] is None:
            return None
        gaps[label] = result["gap_pp"]
    return dict(**gaps,change=gaps["long"]-gaps["short"])


def history(root,market):
    archive(root)
    for path in sorted((root/BASE).glob("*.json")):
        data = n.load(path)
        day = data["day"]
        t = n.stamp(day,"open")+94*n.MIN
        end = n.stamp(day,"close")-10*n.MIN
        for s in NAMES:
            old = measure(data,s)
            if old["status"]!="measured":
                continue
            target = root/FOLDER/path.name
            if not target.exists():
                n.publish(target,dict(day=day,quotes=n.latest(market,end,NAMES)))
            saved = n.load(target)
            if saved["day"]!=day:
                raise ValueError("Changed session")
            raw = dict(entry=data["quotes"]["first"],short=data["quotes"]["last"],long=saved["quotes"])
            paired = compare(s,t+50*n.MIN,t+80*n.MIN,end,raw)
            if paired and abs(paired["short"]-old["net"])>1e-9:
                raise ValueError("Original return mismatch")
            yield day["date"],s,paired


def quality(raw,times):
    from analysis.purchase_quotes import normalize, point_reason
    checks = []
    for key,quotes in raw.items():
        pair = {s:normalize(quotes.get(s)) for s in (*NAMES,"SPY")}
        for s in NAMES:
            reason = point_reason(pair,s,times[key])
            if point_reason(pair,"SPY",times[key])!="pass":
                reason = "benchmark"
            checks.append({"Observation":key,"Stock":s,"Quote check":reason})
    return checks


def report(root,market=None):
    plan = n.load(root/n.ROOT/"exit-plan.json")
    calls = [n.load(root/ROOT/"COST.json"),n.load(root/n.ROOT/"lmt-endpoints.json")]
    times = {k:n.parse_timestamp(plan[k]) for k in ("entry","short","long")}
    recorded = n.parse_timestamp(plan["checked"])
    now = n.utc_now()
    if (n.digest(plan)!=PIN or n.digest(calls)!=plan["calls"] or recorded>now
            or recorded>=times["entry"]):
        raise ValueError("Changed study")
    raw = {}
    for key,at in times.items():
        due = at+16*n.MIN
        path = root/FOLDER/(key+".json")
        if now<due or (market is None and not path.exists()):
            return dict(status="pending",next=key,due=due.isoformat(),checks=quality(raw,times))
        if not path.exists():
            quotes = n.latest(market,at,NAMES)
            now = n.utc_now()
            n.publish(path,dict(pin=PIN,key=key,checked=now.isoformat(),quotes=quotes))
        saved = n.load(path)
        if saved["pin"]!=PIN or saved["key"]!=key or not due<=n.parse_timestamp(saved["checked"])<=now:
            raise ValueError("Quote evidence mismatch")
        raw[key] = saved["quotes"]
    rows = {s:compare(s,**times,raw=raw) for s in NAMES}
    if not all(rows.values()):
        return dict(status="unpaired",rows=rows,checks=quality(raw,times))
    return dict(status="measured",rows=rows,checks=quality(raw,times),change=mean(v["change"] for v in rows.values()))


if __name__=="__main__":
    import sys
    market = n.clients()[1]
    if "--watch" not in sys.argv:
        for row in history(Path.cwd(),market):
            print(row,flush=True)
    else:
        while n.utc_now()<n.parse_timestamp("2026-12-30T21:00Z"):
            try:
                row = report(Path.cwd(),market)
                print(n.utc_now(),row,flush=True)
                if row["status"]!="pending":
                    break
                sleep(max(1,min(900,(n.parse_timestamp(row["due"])-n.utc_now()).total_seconds())))
            except Exception as exc:
                print(type(exc).__name__,flush=True)
                sleep(120)
