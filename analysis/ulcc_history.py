"""Same-time, full-session eligibility before the ULCC ownership disclosure."""
from collections import Counter
from statistics import median
from analysis import ulcc_forward as f
from finance_ai.leadership_forward import stamp

BASE = f.BASE/"ulcc-history"


def assess(day,raw):
    if day["open"]!="09:30" or day["close"]!="16:00" or day["date"]>="2026-12-29":
        raise ValueError("Expected prior full session")
    start = stamp(day,"open")+f.timedelta(minutes=90)
    end = stamp(day,"close")-f.timedelta(minutes=10)
    score = f.evaluate(raw,start,end)
    result = {"date":day["date"],"scored":score["status"]=="measured"}
    for key in ("entry","exit"):
        result[key] = score["checks"][key]["ULCC"]
        q = f.normalize(raw[key].get("ULCC"))
        result[key+"_bps"] = (20000*(q["ask"]-q["bid"])/(q["ask"]+q["bid"])
                              if "error" not in q else None)
    return result


def collect():
    broker,market = f.clients()
    calendar = broker.calendar("2026-11-01","2026-12-28")
    days = [d for d in calendar if d["open"]=="09:30" and d["close"]=="16:00"][-20:]
    dates = [d["date"] for d in days]
    if len(days)!=20 or sorted(set(dates))!=dates or dates[-1]!="2026-12-28":
        raise ValueError("Invalid calendar")
    for day in days:
        path = BASE/(day["date"]+".json")
        if not path.exists():
            entry = stamp(day,"open")+f.timedelta(minutes=90)
            end = stamp(day,"close")-f.timedelta(minutes=10)
            raw = dict(entry=f.latest(market,entry,["ULCC","JETS"]),
                       exit=f.latest(market,end,["ULCC","JETS"]))
            f.publish(path,dict(day=day,raw=raw))
        data = f.load(path)
        if data["day"]!=day:
            raise ValueError("Changed calendar")
        yield assess(day,data["raw"])


def summarize(rows):
    if not rows or len({r["date"] for r in rows})!=len(rows):
        raise ValueError("Empty or repeated sample")
    result = dict(total=len(rows),paired=sum(r["scored"] for r in rows))
    for key in ("entry","exit"):
        spreads = [r[key+"_bps"] for r in rows if r[key+"_bps"] is not None]
        result[key] = dict(counts=dict(Counter(r[key] for r in rows)),
                           median=median(spreads) if spreads else None, available=len(spreads))
    return result


if __name__=="__main__":
    rows = list(collect())
    print(rows[0]["date"],f.digest(rows),summarize(rows))


def archived(root):
    rows = []
    for path in sorted((root/BASE).glob("*.json")):
        data = f.load(path)
        rows.append(assess(data["day"],data["raw"]))
    if f.digest(rows)!="7856386078eaf5096d6f27cb0c936df80278596012af28c2b2174b1560b61e0e":
        raise ValueError("Changed ULCC control sample")
    return summarize(rows)
