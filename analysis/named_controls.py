from pathlib import Path
from analysis.named_purchases import n, ROOT, PIN, ENTRY, END
from finance_ai.leadership_forward import stamp
from statistics import mean, median

NAMES = ["GOOGL","AAPL","GOOG","QQQ"]
BASE = ROOT/"controls"


def times(day):
    start = stamp(day,"open")
    if stamp(day,"close")-start!=390*n.MIN or day["date"]>=ENTRY.date().isoformat():
        raise ValueError("Need a prior full session")
    return start+285*n.MIN,start+380*n.MIN


def collect():
    broker,market = n.clients()
    days = [d for d in broker.calendar("2026-10-01","2026-12-28")
            if stamp(d,"close")-stamp(d,"open")==390*n.MIN][-40:]
    if len(days)!=40:
        raise ValueError("Insufficient history")
    plan = dict(days=days,pin=PIN,names=NAMES)
    path = BASE/"plan.json"
    if not path.exists():
        n.publish(path,plan)
    if n.load(path)!=plan:
        raise ValueError("Changed calendar")
    print(n.digest(plan),flush=True)
    for day in days:
        path = BASE/(day["date"]+".json")
        if not path.exists():
            a,b = times(day)
            quotes = dict(first=n.latest(market,a,NAMES),last=n.latest(market,b,NAMES))
            n.publish(path,dict(day=day,quotes=quotes))
        print(day["date"],flush=True)

PLAN = "5d14087ea5deecc3ca0657b8cdb970a89882104d0e716c2788e711e23974df08"


def score(day,raw):
    a,b = times(day)
    def paired(names):
        r = n.replay(names,a,b,raw)
        return r["gap_pp"] if r["entered"]==len(names) else None
    primary = paired(["GOOGL","AAPL"])
    def growth(symbol):
        def mid(key):
            row = raw[key][symbol]
            return (row["ap"]+row["bp"])/2
        return mid("last")/mid("first")
    gross = None if primary is None else 100*((growth("GOOGL")+growth("AAPL"))/2-growth("SPY"))
    return dict(primary=primary,gross=gross,alternate=paired(["GOOG","AAPL"]),
                tech=paired(["QQQ"]))


def summarize(rows,observed=None):
    values = [r["primary"] for r in rows if r["primary"] is not None]
    if not values:
        raise ValueError("No paired sessions")
    out = dict(total=len(rows),paired=len(values),avg=mean(values),typical=median(values),
               wins=sum(x>0 for x in values),omit_best=mean(sorted(values)[:-1]) if len(values)>1 else None)
    gross = [r["gross"] for r in rows if r["primary"] is not None]
    out.update(gross_avg=mean(gross),gross_wins=sum(x>0 for x in gross))
    for key in ("alternate","tech"):
        diffs = [r["primary"]-r[key] for r in rows if r["primary"] is not None and r[key] is not None]
        out[key] = dict(count=len(diffs),difference=mean(diffs) if diffs else None)
    complete = [r for r in rows if all(r[k] is not None for k in ("primary","alternate","tech"))]
    out["full_count"] = len(complete)
    out["full_wins"] = sum(min(r["primary"],r["alternate"])>max(0,r["tech"]) for r in complete)
    if observed is not None:
        out.update(above_mean_pp=observed-mean(values),lower=sum(v<observed for v in values))
    return out


def report(root,observed=None):
    plan = n.load(root/BASE/"plan.json")
    if n.digest(plan)!=PLAN or plan["pin"]!=PIN or plan["names"]!=NAMES:
        raise ValueError("Unexpected plan")
    rows = []
    for day in plan["days"]:
        data = n.load(root/BASE/(day["date"]+".json"))
        if data["day"]!=day:
            raise ValueError("Session mismatch")
        rows.append(score(day,data["quotes"]))
    return summarize(rows,observed)


if __name__=="__main__":
    collect()
    print(report(Path.cwd()))
