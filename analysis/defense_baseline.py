"""Historical afternoon controls for the White House defense research study."""
from collections import Counter
from pathlib import Path
from statistics import mean, median
from analysis.defense_forward import ROOT, PIN, compare, n, stamp
from analysis.purchase_quotes import normalize, point_reason

BASE = ROOT/"history"
NAMES = ["ITA","XLI"]


def times(day):
    opening,closing = stamp(day,"open"),stamp(day,"close")
    if closing-opening!=390*n.MIN or day["date"]>="2026-12-29":
        raise ValueError("Expected prior full day")
    return opening+5*n.MIN,closing-10*n.MIN


def collect():
    broker,market = n.clients()
    days = [day for day in broker.calendar("2026-10-01","2026-12-28")
            if stamp(day,"close")-stamp(day,"open")==390*n.MIN][-40:]
    if len(set(d["date"] for d in days))!=40:
        raise ValueError("Missing sessions")
    plan = dict(days=days,study=PIN)
    path = BASE/"plan.json"
    if not path.exists():
        n.publish(path,plan)
    if n.load(path)!=plan:
        raise ValueError("Changed calendar")
    print(n.digest(plan),flush=True)
    for day in days:
        target = BASE/(day["date"]+".json")
        if not target.exists():
            a,b = times(day)
            raw = dict(first=n.latest(market,a,NAMES),last=n.latest(market,b,NAMES))
            n.publish(target,dict(day=day,raw=raw))
        print(day["date"],flush=True)

CALENDAR = "4a97153bd8513a11c24b148b4cdef22324561d0d81612acefa32bed5d092a954"


def inspect(a,b,raw):
    result = compare(a,b,raw)
    issues = []
    for key,t in (("first",a),("last",b)):
        quotes = {s:normalize(raw[key].get(s)) for s in NAMES+["SPY"]}
        for s in NAMES:
            reason = point_reason(quotes,s,t)
            if reason!="pass":
                issues.append(f"{key} {s} {reason}")
    if bool(issues)!=(result["status"]=="unpaired"):
        raise ValueError("Quote assessment mismatch")
    return dict(result,issues=issues)


def summarize(rows):
    valid = [r for r in rows if r["status"]=="measured"]
    wins = sum(r["won"] for r in valid)
    out = dict(total=len(rows),paired=len(valid),wins=wins,
               issues=dict(Counter(i for r in rows for i in r.get("issues",[]))))
    if valid:
        for key in ("spy","industrials"):
            values = [r[key] for r in valid]
            out[key] = dict(avg=mean(values),typical=median(values),
                            omit_best=mean(sorted(values)[:-1]) if len(values)>1 else None)
    return out


def history(root):
    plan = n.load(root/BASE/"plan.json")
    if n.digest(plan)!=CALENDAR or plan["study"]!=PIN:
        raise ValueError("Changed study")
    rows = []
    for day in plan["days"]:
        saved = n.load(root/BASE/(day["date"]+".json"))
        if day!=saved["day"]:
            raise ValueError("Changed day")
        rows.append(inspect(*times(day),saved["raw"]))
    return summarize(rows)


def controls(root,decisions,market=None):
    from analysis.defense_forward import PLAN
    dates = {d["date"]:d for d in PLAN["days"][1:]}
    results = []
    for decision in decisions:
        if decision["session"] not in dates or decision["status"]!="no qualifying report":
            continue
        day = dates[decision["session"]]
        a,b = stamp(day,"open")+5*n.MIN,stamp(day,"close")-10*n.MIN
        due = b+16*n.MIN
        if n.utc_now()<due:
            continue
        path = root/ROOT/"no-report"/(day["date"]+".json")
        if market is not None and not path.exists():
            raw = dict(first=n.latest(market,a,NAMES),last=n.latest(market,b,NAMES))
            n.publish(path,dict(study=PIN,day=day,raw=raw,checked=n.utc_now().isoformat()))
        if not path.exists():
            results.append(dict(status="waiting"))
            continue
        saved = n.load(path)
        if saved["study"]!=PIN or saved["day"]!=day or not due<=n.parse_timestamp(saved["checked"])<=n.utc_now():
            raise ValueError("Changed control")
        results.append(inspect(a,b,saved["raw"]))
    return summarize(results)
