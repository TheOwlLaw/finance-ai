"""Secondary 30-minute entry comparison on the same defense ETF sessions."""
from pathlib import Path
from finance_ai.leadership_forward import stamp
from statistics import mean
from analysis.defense_baseline import BASE, CALENDAR, NAMES, inspect, n, summarize, times

LATE = BASE/"late"


def fixed_start(a,b,early,late):
    """Start both in cash at minute five. Retain cash on rejected entry only."""
    def mid(q):
        return (q["ap"]+q["bp"])/2
    old = n.replay(["ITA"],a,b,early)
    new = n.replay(["ITA"],a+25*n.MIN,b,late)
    if old["gap_pp"] is None or new["gap_pp"] is None:
        return None
    spy = mid(early["last"]["SPY"])/mid(early["first"]["SPY"])
    def net(raw,result):
        growth = raw["last"]["ITA"]["bp"]/raw["first"]["ITA"]["ap"]*.999/1.001 if result["entered"] else 1.
        return 100*(growth-spy)
    return net(early,old),net(late,new)


def historical(root,market=None):
    plan = n.load(root/BASE/"plan.json")
    if n.digest(plan)!=CALENDAR:
        raise ValueError("Changed calendar")
    pairs = []
    for day in plan["days"]:
        a,b = times(day)
        at = a+25*n.MIN
        name = day["date"]+".json"
        old = n.load(root/BASE/name)
        if old["day"]!=day:
            raise ValueError("Wrong controls")
        path = root/LATE/name
        if not path.exists() and market is not None:
            quotes = n.latest(market,at,NAMES)
            n.publish(path,dict(at=at.isoformat(),pin=n.digest(old),quotes=quotes))
            print(name,flush=True)
        saved = n.load(path)
        if saved["at"]!=at.isoformat() or saved["pin"]!=n.digest(old):
            raise ValueError("Changed quotes")
        late = dict(first=saved["quotes"],last=old["raw"]["last"])
        pairs.append((inspect(a,b,old["raw"]),inspect(at,b,late),fixed_start(a,b,old["raw"],late)))
    return pairs


def results(pairs):
    early,late,fixed = zip(*pairs)
    common = [(a,b) for a,b,_ in pairs if a["status"]==b["status"]=="measured"]
    added = [b for a,b,_ in pairs if a["status"]=="unpaired" and b["status"]=="measured"]
    complete = [x for x in fixed if x is not None]
    return dict(early=summarize(early),late=summarize(late),added=summarize(added),
                lost=sum(a["status"]=="measured" and b["status"]=="unpaired" for a,b,_ in pairs),
                common=len(common),common_change=mean(b["spy"]-a["spy"] for a,b in common) if common else None,
                fixed_n=len(complete),cash=[mean(x) for x in zip(*complete)])


def forward(root,decisions,market=None):
    from analysis.defense_forward import PLAN, ROOT
    days = {day["date"]:day for day in PLAN["days"]}
    rows = []
    for item in decisions:
        if item["status"] not in ("measured","unpaired"):
            continue
        day = days[item["session"]]
        a,b = stamp(day,"open")+5*n.MIN,stamp(day,"close")-10*n.MIN
        at = a+25*n.MIN
        original = n.load(root/ROOT/(day["date"]+".quotes"))
        path = root/ROOT/"timing"/(day["date"]+".json")
        if market is not None and not path.exists():
            quotes = n.latest(market,at,NAMES)
            n.publish(path,dict(pin=n.digest(original),at=at.isoformat(),quotes=quotes))
        if not path.exists():
            continue
        saved = n.load(path)
        if saved["pin"]!=n.digest(original) or saved["at"]!=at.isoformat():
            raise ValueError("Changed timing comparison")
        raw = original["quotes"]
        later = dict(first=saved["quotes"],last=raw["last"])
        fixed = fixed_start(a,b,raw,later)
        rows.append({"Session":day["date"],"Sample":item["sample"],"5 min":item["status"],
                     "30 min":inspect(at,b,later)["status"],
                     "5 min vs SPY (pp)":fixed[0] if fixed else None,
                     "30 min vs SPY (pp)":fixed[1] if fixed else None})
    return rows


if __name__=="__main__":
    print(results(historical(Path.cwd(),n.clients()[1])))
