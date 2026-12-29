"""Same quote rules as the additional purchase basket, before headline publication."""
from datetime import timedelta
from pathlib import Path
from statistics import mean, median
from analysis import disclosed_outcome as q
from finance_ai.leadership_forward import stamp

BASE = q.OUT.parent/"prior-quotes"


def score(day,raw):
    entry = stamp(day,"open")+timedelta(minutes=7)
    end = stamp(day,"close")-timedelta(seconds=5)
    result = q.replay(q.NAMES,entry,end,raw)
    gap = result["gap_pp"] if result["entered"] else None
    cash = active = None
    if gap is not None:
        def mid(key):
            quote = raw[key]["SPY"]
            return (quote["ap"]+quote["bp"])/2
        weight = result["entered"]/len(q.NAMES)
        cash = 100*(1-weight)*(1-mid("last")/mid("first"))
        active = (gap-cash)/weight
    return dict(date=day["date"],entered=result["entered"],gap=gap,
                cash_pp=cash,active_pp=active)


def summarize(rows):
    values = [r["gap"] for r in rows if r["gap"] is not None]
    if len({r["date"] for r in rows})!=len(rows):
        raise ValueError("Repeated session")
    return dict(total=len(rows),measured=len(values),wins=sum(v>0 for v in values),
                mean_pp=mean(values) if values else None,median_pp=median(values) if values else None,
                entries=sum(r["entered"] for r in rows))


def prior(root):
    paths = sorted((root/BASE).glob("*.json"))
    rows = []
    for path in paths:
        saved = q.load(path)
        if saved["names"]!=q.NAMES or saved["day"]["date"]!=path.stem:
            raise ValueError("Quote sample changed")
        rows.append(score(saved["day"],saved["raw"]))
    if len(rows)!=21 or rows[0]["date"]!="2026-11-23" or rows[-1]["date"]!="2026-12-22":
        raise ValueError("Incomplete prior sessions")
    if q.digest(rows)!="a2b9d97238361f8f939d432803759af9dd1d3b9559327594764d240cbc4278d3":
        raise ValueError("Changed baseline scores")
    return rows


def run(root):
    q.verify(root)
    broker,market = q.clients()
    days = broker.calendar("2026-11-01","2026-12-22")[-21:]
    dates = [d["date"] for d in days]
    if len(days)!=21 or dates!=sorted(set(dates)) or dates[-1]!="2026-12-22":
        raise ValueError("Unexpected calendar")
    rows = []
    for day in days:
        path = root/BASE/(day["date"]+".json")
        if not path.exists():
            raw = dict(first=q.latest(market,stamp(day,"open")+timedelta(minutes=7),q.NAMES),
                       last=q.latest(market,stamp(day,"close")-timedelta(seconds=5),q.NAMES))
            q.publish(path,dict(names=q.NAMES,day=day,raw=raw))
        saved = q.load(path)
        if saved["day"]!=day or saved["names"]!=q.NAMES:
            raise ValueError("Quote sample changed")
        rows.append(score(day,saved["raw"]))
        print(rows[-1],flush=True)
    print(summarize(rows))
    for key in ("cash_pp","active_pp"):
        values = [r[key] for r in rows if r[key] is not None]
        if values:
            print(key,mean(values),sum(v>0 for v in values))


if __name__=="__main__":
    run(Path.cwd())
