"""Prior same-clock direction and break-even fees for COST and LMT."""
from statistics import mean, median
from analysis.news_endpoints import n, signal

BASE = n.ROOT/"cost-lmt-controls"
NAMES = ("COST","LMT")


def measure(saved,s):
    day = saved["day"]
    t = n.stamp(day,"open")+94*n.MIN
    if day["date"]>="2026-12-29" or t+81*n.MIN>n.stamp(day,"close"):
        raise ValueError("Unexpected session")
    bars, raw = saved["bars"],saved["quotes"]
    required = [t+i*n.MIN for i in (range(6) if s=="COST" else (0,5))]
    if any(not set(required).issubset({n.parse_timestamp(b["t"]) for b in bars[name]})
           for name in (s,"SPY")):
        return dict(status="missing")
    x = (n.signal if s=="COST" else signal)(bars,s,t)
    if x<=0:
        return dict(status="no lead")
    result = n.result(raw,s,t,x)
    if result["status"]!="measured":
        return dict(status="unpaired")
    first,last = raw["first"],raw["last"]
    spy = (last["SPY"]["ap"]+last["SPY"]["bp"])/(first["SPY"]["ap"]+first["SPY"]["bp"])
    crossed = last[s]["bp"]/first[s]["ap"]
    # Solve crossed*(1-f)/(1+f) == spy for symmetric cost f.
    fee = 10000*(crossed-spy)/(crossed+spy)
    return dict(status="measured",gross=result["price_gap_pp"],cross=100*(crossed-spy),
                net=result["stock_net_pp"],fee=fee)


def capture():
    broker,market = n.clients()
    days = broker.calendar("2026-11-01","2026-12-28")[-20:]
    if len(days)!=20 or market.feed!="sip":
        raise ValueError("Bad sample")
    for day in days:
        t = n.stamp(day,"open")+94*n.MIN
        path = BASE/(day["date"]+".json")
        if not path.exists():
            bars = market.adjusted_minutes_batch([*NAMES,"SPY"],t.isoformat(),(t+5*n.MIN).isoformat())
            raw = dict(first=n.latest(market,t+50*n.MIN,NAMES),last=n.latest(market,t+80*n.MIN,NAMES))
            n.publish(path,dict(day=day,bars=bars,quotes=raw))


def summarize(rows):
    scored = [r for r in rows if r["status"]=="measured"]
    result = dict(total=len(rows),missing=sum(r["status"]=="missing" for r in rows),
                  unpaired=sum(r["status"]=="unpaired" for r in rows),measured=len(scored))
    if scored:
        for key in ("gross","cross","net"):
            values = [r[key] for r in scored]
            result[key] = mean(values)
            result[key+"_wins"] = sum(v>0 for v in values)
        result["median_bps"] = median(r["fee"] for r in scored)
    return result


def archive(root):
    data = [n.load(p) for p in sorted((root/BASE).glob("*.json"))]
    if n.digest(data)!="16f97d530c65b54eeced0ae492307442d7c2f743c08543fe9f3da2990090be22":
        raise ValueError("Changed history")
    return {s:summarize([measure(d,s) for d in data]) for s in NAMES}


if __name__=="__main__":
    from pathlib import Path
    capture()
    print(archive(Path.cwd()))
