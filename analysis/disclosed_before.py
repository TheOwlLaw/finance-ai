"""Historical price changes before receipt of the December 29 purchase snapshot."""
from datetime import timedelta
from pathlib import Path
from statistics import mean
from analysis import disclosed_outcome as q
from analysis.purchase_window import stamp
from analysis.praise_peers import session
from finance_ai.strategy_experiment import NY

OUT = q.OUT.with_name("before-receipt.json")


def groups(snapshot,calendar):
    result = {}
    for item in snapshot["hits"]:
        symbol = q.match(item["title"])["symbol"]
        if symbol not in q.NAMES:
            continue
        published = q.parse_timestamp(item["published"])
        start,_ = session(calendar,published)
        if start.second or start.microsecond:
            start = start.replace(second=0,microsecond=0)+timedelta(minutes=1)
        result.setdefault(start,[]).append(symbol)
    if sorted(s for names in result.values() for s in names)!=q.NAMES:
        raise ValueError("Unexpected selection")
    return result


def report(root,write=False):
    q.verify(root)
    snapshot = q.load(root/q.BASE/"20261229T07Z.json")
    path = root/OUT
    if not path.exists() and write:
        broker,market = q.clients()
        calendar = broker.calendar("2026-12-24","2026-12-28")
        end = stamp(calendar[-1],"close")-timedelta(seconds=5)
        starts = groups(snapshot,calendar)
        first = {t.isoformat():q.latest(market,t,names) for t,names in starts.items()}
        q.publish(path,dict(pin=q.PIN,calendar=calendar,first=first,last=q.latest(market,end,q.NAMES)))
    data = q.load(path)
    calendar = data["calendar"]
    if data["pin"]!=q.PIN or [d["date"] for d in calendar]!=["2026-12-24","2026-12-28"]:
        raise ValueError("Unexpected dates")
    end = stamp(calendar[-1],"close")-timedelta(seconds=5)
    if end>=q.parse_timestamp(snapshot["anchor"]):
        raise ValueError("Receipt overlaps historical window")
    rows = []
    for t,names in sorted(groups(snapshot,calendar).items()):
        for symbol in names:
            score = q.replay([symbol],t,end,dict(first=data["first"][t.isoformat()],last=data["last"]))
            gap = score["gap_pp"] if score["entered"] else None
            reason = score["rejected"].get(symbol) or score["exit_issues"].get(symbol)
            rows.append({"Ticker":symbol,"Start ET":t.astimezone(NY).strftime("%b %d %H:%M"),
                         "Status":"Measured" if gap is not None else reason or "Missing benchmark",
                         "vs SPY (pp)":gap})
    return rows


if __name__=="__main__":
    rows = report(Path.cwd(),True)
    print(rows)
    gaps = [r["vs SPY (pp)"] for r in rows if r["vs SPY (pp)"] is not None]
    if gaps:
        print(len(gaps),sum(g>0 for g in gaps),mean(gaps))
