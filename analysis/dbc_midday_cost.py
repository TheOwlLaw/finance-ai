"""Fixed point execution comparison for midday predictions."""
from collections import Counter
from statistics import mean
from analysis.dbc_midday_replay import BASE, MIN, clients, collect, digest, load, publish, sleep, stamp
from analysis.delayed_news import latest, replay


def measure(call,market=None):
    day,pick,x,y = call
    if pick not in ("DBC","SPY"):
        return None
    return price_window(call,market)


def price_window(call,market=None):
    day,pick,x,y = call
    start = stamp(day,"open")
    entry,end = start+240*MIN,start+380*MIN
    path = BASE/"quotes"/(day["date"]+".json")
    if not path.exists() and market is not None:
        first = latest(market,entry,["DBC"])
        sleep(1)
        last = latest(market,end,["DBC"])
        publish(path,dict(pin=digest(call),raw=dict(first=first,last=last)))
        sleep(1)
    saved = load(path)
    if saved["pin"]!=digest(call):
        raise ValueError("Prediction changed")
    raw = saved["raw"]
    result = replay(["DBC"],entry,end,raw)
    if not result["entered"] or result["gap_pp"] is None:
        return dict(date=day["date"],status="unpriced",pick=pick)
    def ratio(s):
        return sum(raw["last"][s][k] for k in ("ap","bp"))/sum(raw["first"][s][k] for k in ("ap","bp"))
    gap = 100*(ratio("DBC")-ratio("SPY"))
    spread = 100*(raw["last"]["DBC"]["bp"]/raw["first"]["DBC"]["ap"]-ratio("SPY"))
    return dict(date=day["date"],status="measured",pick=pick,gross=gap,cross=spread,
                dbc_net=result["gap_pp"],net=result["gap_pp"] if pick=="DBC" else 0.)


def summarize(calls,rows):
    valid = [r for r in rows if r["status"]=="measured"]
    print(Counter(p for d,p,x,y in calls),Counter(r["status"] for r in rows))
    prices = {d["date"]:y for d,p,x,y in calls if p=="DBC" and y is not None}
    paired = [r for r in valid if r["date"] in prices]
    if paired:
        print("matched",len(paired),mean(prices[r["date"]] for r in paired),
              mean(r["gross"] for r in paired),mean(r["cross"] for r in paired),mean(r["net"] for r in paired))
    if valid:
        for key in ("gross","cross","net"):
            values = [r[key] for r in valid]
            print(key,mean(values),sum(v>0 for v in values))
        for month in sorted({r["date"][:7] for r in valid}):
            block = [r["net"] for r in valid if r["date"].startswith(month)]
            print(month,len(block),mean(block))


if __name__=="__main__":
    import sys
    market = clients()[1] if "--capture" in sys.argv else None
    calls = list(collect())
    if digest(calls)!="f8bc9acdb208fee31ff4abc81fefbacf21aad27efda571de6855fcf1ca22fc17":
        raise ValueError("Changed historical calls")
    rows = [r for c in calls if (r:=measure(c,market))]
    summarize(calls,rows)
