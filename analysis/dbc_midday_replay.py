"""Chronological check outside both archived DBC midday samples."""
from analysis.dbc_midday import (OUT, FOLDERS, FUNDS, MIN, Path, clients, index, sample,
    load, digest, matched, publish, stamp, stats, decision)
from time import sleep

BASE = OUT/"replay"
CAL = BASE/"calendar.json"


def predict(history,day,x):
    if not x:
        return "Missing" if x is None else "Flat"
    return decision([stats([r for r in block if r[0]<day],x) for block in history])


def collect(market=None):
    history = [list(sample(f)) for f in FOLDERS]
    if digest(history)!=load(OUT/"call.json")["history"]:
        raise ValueError("History changed")
    excluded = {d for block in history for d,_,_ in block}
    days = load(CAL)["days"]
    dates = [d["date"] for d in days]
    if dates!=sorted(set(dates)) or dates[0]!="2026-01-02" or dates[-1]!="2026-12-28":
        raise ValueError("Wrong calendar")
    for i in range(0,len(days),15):
        batch = [d for d in days[i:i+15] if d["date"] not in excluded and
                 stamp(d,"close")-stamp(d,"open")==390*MIN]
        if not batch:
            continue
        path = BASE/(batch[0]["date"]+".json")
        if not path.exists() and market is not None:
            if market.feed!="sip":
                raise ValueError("Unexpected feed")
            bars = market.adjusted_minutes_batch(list(FUNDS),batch[0]["date"],batch[-1]["date"]+"T23:59:59Z")
            publish(path,dict(days=batch,bars=bars))
            sleep(1)
        saved = load(path)
        if saved["days"]!=batch:
            raise ValueError("Changed sessions")
        bars = index(saved["bars"])
        for day in batch:
            start = stamp(day,"open")
            x = matched(bars,start+5*MIN,200)
            pick = predict(history,day["date"],x)
            y = matched(bars,start+240*MIN,140)
            yield day,pick,x,y


if __name__=="__main__":
    import sys
    from collections import Counter
    market = None
    if "--capture" in sys.argv:
        broker,market = clients()
        if not CAL.exists():
            publish(CAL,dict(days=broker.calendar("2026-01-01","2026-12-28")))
    calls = list(collect(market))
    print(len(calls),Counter(p for d,p,x,y in calls),digest(calls))
