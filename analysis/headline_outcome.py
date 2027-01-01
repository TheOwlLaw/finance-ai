"""December 29 company-name continuation study, independent of paper fills."""
from contextlib import closing
from pathlib import Path
import sqlite3
from statistics import mean

from analysis.headline_watch import FILE, END
from analysis.news_continuation import score, MIN, clients
from analysis.tagged_minute import OPEN
from finance_ai.afternoon_breadth import load
from finance_ai.timeutils import utc_now, parse_timestamp

DUE = END+16*MIN
OUTPUT = FILE.with_name("returns.json")
GROUPS = ("outside","direct")


def select(db):
    selected = {}
    for article,symbol,group,received,created,updated in db.execute("""
        SELECT id,symbol,category,received,created,updated FROM first_seen JOIN mentions USING(id)
        WHERE timely=1 AND id IN (SELECT id FROM mentions GROUP BY id HAVING count(*)=1)
        ORDER BY received,id"""):
        at,p,u = map(parse_timestamp,(received,created,updated))
        start = at.replace(second=0,microsecond=0)+MIN
        if group not in GROUPS or at<OPEN or start+37*MIN>END:
            continue
        if not p<=u<=at<=p+15*MIN:
            raise ValueError("Invalid receipt")
        selected.setdefault((group,symbol),dict(article=article,symbol=symbol,group=group,
                            received=received,start=start.isoformat()))
    return list(selected.values())


FINAL = DUE+30*MIN


def evaluate(items, raw, checked):
    rows = []
    for item in items:
        start = parse_timestamp(item["start"])
        series = raw[item["start"]]
        expected = {start+i*MIN for i in range(37)}
        missing = {}
        for name in (item["symbol"],"SPY"):
            times = [parse_timestamp(b["t"]) for b in series[name]]
            if not times or not set(times)<=expected or times!=sorted(set(times)):
                raise ValueError("Invalid minute sequence")
            if len(times)<37:
                missing[name] = 37-len(times)
        if missing:
            if checked<FINAL:
                raise ValueError("Retry incomplete prices")
            rows.append(dict(symbol=item["symbol"],group=item["group"],start=item["start"],
                             missing_minutes=missing,signed_pp=None))
            continue
        first,after = score(series,item["symbol"],start)
        rows.append(dict(symbol=item["symbol"],group=item["group"],start=item["start"],
                         initial_pp=first,relative_pp=after,
                         signed_pp=after if first>0 else -after if first<0 else 0.))
    return rows


def report(root, write=False):
    now = utc_now()
    with closing(sqlite3.connect((root/FILE).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        items = select(db)
        checks = [(parse_timestamp(at),overlap) for at,overlap in db.execute(
            "SELECT received,overlap FROM checks ORDER BY received") if OPEN<=parse_timestamp(at)<END]
    minutes = len({t.replace(second=0,microsecond=0) for t,_ in checks})
    info = dict(minutes=minutes,no_overlap=sum(o==0 for _,o in checks),eligible=len(items))
    if now<DUE:
        return dict(status="pending",**info)
    if not checks:
        return dict(status="no session coverage",**info)
    if not items:
        return dict(status="no qualifying mentions",**info)
    path = root/OUTPUT
    if not path.exists():
        if not write:
            return dict(status="awaiting prices",**info)
        from analysis.forecast_watch import publish
        broker,market = clients()
        checked = parse_timestamp(broker.clock()["timestamp"])
        if market.feed!="sip" or checked<DUE or abs((utc_now()-checked).total_seconds())>30:
            raise ValueError("Clock or feed mismatch")
        batches = {}
        for item in items:
            batches.setdefault(item["start"],{"SPY"}).add(item["symbol"])
        raw = {key:market.adjusted_minutes_batch(sorted(names),key,
               (parse_timestamp(key)+36*MIN).isoformat()) for key,names in batches.items()}
        publish(path,dict(checked=checked.isoformat(),items=items,feed=market.feed,
                          raw=raw,rows=evaluate(items,raw,checked)))
    saved = load(path)
    if (saved["items"]!=items or saved["feed"]!="sip" or
            not DUE<=parse_timestamp(saved["checked"])<=utc_now()):
        raise ValueError("Archive changed")
    rows = evaluate(items,saved["raw"],parse_timestamp(saved["checked"]))
    if rows!=saved["rows"]:
        raise ValueError("Unreproducible scores")
    summary = []
    for group in GROUPS:
        subset = [r for r in rows if r["group"]==group]
        scores = [r["signed_pp"] for r in subset if r["signed_pp"] is not None]
        summary.append({"Tags":group,"Scored":len(scores),"Incomplete":len(subset)-len(scores),
                        "Mean signed gap (pp)":round(mean(scores),4) if scores else None})
    return dict(status="scored" if any(r["signed_pp"] is not None for r in rows) else "incomplete prices",summary=summary,rows=rows,**info)


if __name__=="__main__":
    from time import sleep
    while utc_now()<DUE+7*1440*MIN:
        try:
            result = report(Path.cwd(),True)
            print(utc_now(),result,flush=True)
            if result["status"]!="pending":
                break
        except Exception as exc:
            print(utc_now(),type(exc).__name__,flush=True)
        sleep(min(900,max(120,(DUE-utc_now()).total_seconds())))
