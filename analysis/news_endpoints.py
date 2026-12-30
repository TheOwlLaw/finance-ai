"""Separate December 29 LMT test, requiring real prices at both endpoints."""
from math import isfinite
from pathlib import Path
from time import sleep
from analysis import delayed_news as n

PIN = "baf02d3bda323371810cb2c2d5bb00e906359fccd4236a29fbd48c45d3738f4c"
BASE = n.ROOT/"lmt-history"


def signal(bars, symbol, t):
    expected = [t+i*n.MIN for i in range(6)]
    def growth(s):
        times = [n.parse_timestamp(v["t"]) for v in bars[s]]
        if (any(v not in expected for v in times) or times!=sorted(set(times))
                or not times or times[0]!=t or times[-1]!=expected[-1]):
            raise ValueError("Missing endpoint or invalid chronology")
        prices = [v["o"] for v in bars[s]]
        if not all(isfinite(p) and p>0 for p in prices):
            raise ValueError("Invalid price")
        return prices[-1]/prices[0]
    return 100*(growth(symbol)-growth("SPY"))


def report(root,market=None):
    call = n.load(root/n.ROOT/"lmt-endpoints.json")
    if n.digest(call)!=PIN:
        raise ValueError("Changed prediction")
    t = n.parse_timestamp(call["pair"]["trader"])
    checked = n.parse_timestamp(call["checked"])
    x = signal(call["bars"],"LMT",t)
    if (not t+22*n.MIN<=checked<t+50*n.MIN or checked>n.utc_now()
            or call["pick"]!=("LMT" if x>0 else "SPY")):
        raise ValueError("Invalid call")
    return dict(initial=x,**n.capture(market,"LMT",t,x,root))


def coverage(root,sources=None):
    if sources:
        b,m = sources
        days = b.calendar("2026-11-01","2026-12-28")[-20:]
        if len(days)!=20 or m.feed!="sip":
            raise ValueError("Invalid sample")
        for day in days:
            t = n.stamp(day,"open")+94*n.MIN
            path = root/BASE/(day["date"]+".json")
            if not path.exists():
                bars = m.adjusted_minutes_batch(["LMT","SPY"],t.isoformat(),(t+5*n.MIN).isoformat())
                n.publish(path,dict(day=day,bars=bars))
    counts = dict(complete=0,interior=0,missing=0)
    paths = sorted((root/BASE).glob("*.json"))
    if len(paths)!=20:
        return None
    for path in paths:
        data = n.load(path)
        if data["day"]["date"]!=path.stem or path.stem>="2026-12-29":
            raise ValueError("Changed calendar")
        t = n.stamp(data["day"],"open")+94*n.MIN
        bars = data["bars"]
        if any(not {t,t+5*n.MIN}.issubset({n.parse_timestamp(v["t"]) for v in bars[s]})
               for s in ("SPY","LMT")):
            counts["missing"]+=1
            continue
        signal(bars,"LMT",t)
        counts["complete" if len(bars["LMT"])==len(bars["SPY"])==6 else "interior"]+=1
    return counts


if __name__=="__main__":
    import sys
    sources = n.clients()
    if "--watch" not in sys.argv:
        print(coverage(Path.cwd(),sources))
    else:
        while n.utc_now()<n.parse_timestamp("2026-12-30T21:00Z"):
            try:
                row = report(Path.cwd(),sources[1])
                print(n.utc_now(),row,flush=True)
                if row["status"]!="pending":
                    break
                sleep(max(1,min(600,(n.parse_timestamp(row["due"])-n.utc_now()).total_seconds())))
            except Exception as exc:
                print(type(exc).__name__,flush=True)
                sleep(120)
