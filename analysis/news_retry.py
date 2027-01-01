"""One 15-second retry at each failed checkpoint. Archived controls only."""
from collections import Counter
from datetime import timedelta
from statistics import mean
from time import sleep
from analysis.news_filter_controls import SAMPLES, n
from analysis.purchase_quotes import normalize, point_reason

BASE = n.ROOT/"retry-controls"


def reason(symbol,at,quotes):
    pair = {s:normalize(quotes.get(s)) for s in (symbol,"SPY")}
    if point_reason(pair,"SPY",at)!="pass":
        return "benchmark"
    return point_reason(pair,symbol,at)


def check(symbol,t,raw,fetch):
    accepted = {}
    failures = {}
    for label,minutes in (("first",50),("last",80)):
        at = t+minutes*n.MIN
        quotes = raw[label]
        problem = reason(symbol,at,quotes)
        if problem!="pass":
            failures[label] = problem
            at += timedelta(seconds=15)
            quotes = fetch(at)
            if reason(symbol,at,quotes)!="pass":
                return dict(failures=failures,status="failed "+label)
        accepted[label] = (at,quotes)
    entry,first = accepted["first"]
    end,last = accepted["last"]
    result = n.replay([symbol],entry,end,dict(first=first,last=last))
    if result["entered"]!=1 or result["gap_pp"] is None:
        raise ValueError("Inconsistent replay")
    return dict(failures=failures,status="recovered" if failures else "original",net=result["gap_pp"])


def study(index,market=None):
    folder,names,offset,pin = SAMPLES[index]
    data = [n.load(p) for p in sorted(folder.glob("*.json"))]
    if n.digest(data)!=pin:
        raise ValueError("Changed archive")
    def fetch(at):
        path = BASE/f"{index}-{at.strftime('%Y%m%d-%H%M%S')}.json"
        if not path.exists() and market is not None:
            sleep(1)
            n.publish(path,dict(at=at.isoformat(),names=list(names),quotes=n.latest(market,at,names)))
        saved = n.load(path)
        if saved["names"]!=list(names) or saved["at"]!=at.isoformat():
            raise ValueError("Changed retry")
        return saved["quotes"]
    for d in data:
        t = n.stamp(d["day"],"open")+offset*n.MIN
        for s in names:
            if any(len(d["bars"][key])<6 for key in (s,"SPY")):
                continue
            x = n.signal(d["bars"],s,t)
            original = n.result(d["quotes"],s,t,x)
            trial = check(s,t,d["quotes"],fetch)
            if original["status"]=="measured":
                if trial["status"]!="original" or trial["net"]!=original["stock_net_pp"]:
                    raise ValueError("Original score changed")
            elif trial["status"]=="original":
                raise ValueError("Unexpected new score without retry")
            yield dict(day=d["day"]["date"],stock=s,lead=x>0,**trial)


if __name__=="__main__":
    import sys
    market = n.clients()[1] if "--capture" in sys.argv else None
    for index in range(3):
        rows = list(study(index,market))
        print(index,Counter(r["status"] for r in rows),Counter(tuple(r["failures"].items()) for r in rows))
        for group in ("original","recovered"):
            values = [r["net"] for r in rows if r["status"]==group and r["lead"]]
            if values:
                print(group,len(values),mean(values),sum(v>0 for v in values))
