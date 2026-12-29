"""Fresh secondary purchase headlines, next eligible open through close. No orders."""
from datetime import timedelta
from pathlib import Path
import re
from time import sleep
import sys
from analysis import disclosed_outcome as q
from analysis.disclosed_purchases import coverage, END
from analysis.praise_forward import CAL
from analysis.purchase_window import stamp

START = q.parse_timestamp("2026-12-29T14:15Z")
STOP = q.parse_timestamp("2027-02-04T00:00Z")
BASE = Path("research_runs/disclosed-fresh-v1")


def baskets(rows,now):
    groups = {}
    seen = {}
    for r in sorted(rows,key=lambda x:(x["received"],x["source"])):
        p,t,s = r["published"],r["received"],r["symbol"]
        if not (START<=p<=t<=now and t<END and t-p<=timedelta(hours=6)
                and re.fullmatch("[A-Z]{1,5}",s) and s!="SPY"):
            continue
        if s in seen and t-seen[s]<timedelta(days=7):
            continue
        day = next((d for d in CAL if stamp(d,"open")>=t+timedelta(minutes=15)),None)
        if day is None:
            continue
        seen[s] = t
        groups.setdefault(day["date"],[]).append((s,r["reported_name"],t.isoformat(),r["source"]))
    return groups


def report(root,now,write=False):
    rows,stats = coverage(root,now)
    output = []
    if not stats:
        return output
    fresh = [r for r in rows if r["published"]>=stats["start"]]
    for date,items in baskets(fresh,now).items():
        day = next(d for d in CAL if d["date"]==date)
        entry = stamp(day,"open")+timedelta(minutes=7)
        end = stamp(day,"close")-timedelta(seconds=5)
        due = end+timedelta(minutes=16,seconds=5)
        names = sorted(item[0] for item in items)
        row = {"Session":date,"Tickers":", ".join(names),"Reported names":len({i[1] for i in items}),
               "Status":"Pending"}
        output.append(row)
        if now<due:
            continue
        path = root/BASE/(date+".json")
        key = q.digest([items,entry.isoformat(),end.isoformat()])
        if write and not path.exists():
            broker,market = q.clients()
            checked = q.checked_time(broker)
            actual, = broker.calendar(date,date)
            if checked<due or any(actual[k]!=day[k] for k in day):
                raise ValueError("Clock or session mismatch")
            raw = dict(first=q.latest(market,entry,names),last=q.latest(market,end,names))
            q.publish(path,dict(key=key,checked=checked.isoformat(),raw=raw))
        if not path.exists():
            row["Status"]="Awaiting quotes"
            continue
        saved = q.load(path)
        if saved["key"]!=key or not due<=q.parse_timestamp(saved["checked"])<=q.utc_now():
            raise ValueError("Changed basket")
        score = q.replay(names,entry,end,saved["raw"])
        valid = score["entered"] and score["gap_pp"] is not None
        row.update({"Entered":score["entered"],"Status":"Measured" if valid else "Unmeasured",
                    "vs SPY (pp)":score["gap_pp"] if valid else None})
    return output


if __name__=="__main__":
    while q.utc_now()<STOP:
        try:
            print(q.utc_now(),len(report(Path.cwd(),q.utc_now(),True)),"sessions",flush=True)
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(q.utc_now(),type(exc).__name__,flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(900)
