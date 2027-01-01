"""Apply the frozen six-name comparison to earlier sessions."""
from analysis.chip_exits import SAMPLES, BASE, compare, n, report, sleep


def earlier(market=None):
    folder,_,offset,pin = SAMPLES[0]
    names = SAMPLES[1][1]
    data = [n.load(p) for p in sorted(folder.glob("*.json"))]
    if n.digest(data)!=pin:
        raise ValueError("Changed calendar archive")
    for d in data:
        day = d["day"]
        start = n.stamp(day,"open")+offset*n.MIN
        times = dict(entry=start+50*n.MIN,short=start+80*n.MIN,long=n.stamp(day,"close")-10*n.MIN)
        path = BASE/"earlier-six"/(day["date"]+".json")
        if not path.exists() and market is not None:
            if market.feed!="sip":
                raise ValueError("Expected SIP")
            bars = market.adjusted_minutes_batch(names+["SPY"],start.isoformat(),(start+5*n.MIN).isoformat())
            raw = {}
            for k,t in times.items():
                sleep(1)
                raw[k] = n.latest(market,t,names)
            n.publish(path,dict(day=day,names=names,bars=bars,raw=raw))
            print(day["date"],flush=True)
        saved = n.load(path)
        if saved["day"]!=day or saved["names"]!=names:
            raise ValueError("Session mismatch")
        for s in names:
            if any(len(saved["bars"].get(key,[]))<6 for key in (s,"SPY")):
                yield day["date"],s,None,None
                continue
            x = round(n.signal(saved["bars"],s,start),4)
            yield day["date"],s,x,compare(s,**times,raw=saved["raw"])


if __name__=="__main__":
    import sys
    records = list(earlier(n.clients()[1] if "--capture" in sys.argv else None))
    valid = [r for r in records if r[2] is not None]
    print("Missing signals",len(records)-len(valid))
    for sign in (-1,1):
        print(sign,report(valid,sign))
