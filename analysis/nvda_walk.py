"""Chronological NVDA signal comparison on sessions before the December baseline."""
from statistics import mean
from math import isfinite
from analysis import delayed_news as news

BASE = news.ROOT/"earlier-clock"
WINDOW = 20


def capture():
    broker, market = news.clients()
    days = broker.calendar("2026-07-01","2026-11-27")[-80:]
    dates = [d["date"] for d in days]
    if (len(days)!=80 or dates!=sorted(set(dates)) or dates[-1]!="2026-11-27"
            or market.feed!="sip"):
        raise ValueError("Calendar or feed mismatch")
    for i,day in enumerate(days):
        path = BASE/(day["date"]+".json")
        t = news.stamp(day,"open")+4*news.MIN
        if t+81*news.MIN>news.stamp(day,"close"):
            raise ValueError("Insufficient session")
        if not path.exists():
            bars = market.adjusted_minutes_batch(["NVDA","SPY"],t.isoformat(),(t+5*news.MIN).isoformat())
            raw = dict(first=news.latest(market,t+50*news.MIN,["NVDA"]),
                       last=news.latest(market,t+80*news.MIN,["NVDA"]))
            news.publish(path,dict(day=day,bars=bars,quotes=raw))
        saved = news.load(path)
        if saved["day"]!=day:
            raise ValueError("Changed session")
        x = news.signal(saved["bars"],"NVDA",t)
        outcome = news.result(saved["quotes"],"NVDA",t,x)
        yield day["date"], x, outcome.get("stock_net_pp")
        if (i+1)%10==0:
            print("Sessions captured",i+1,flush=True)


def choose(history, signal):
    matching = sorted(net for x,net in history if net is not None and x*signal>0)
    return len(matching)>=5 and mean(matching[:-1])>0


def walk(rows):
    dates = [d for d,_,_ in rows]
    if dates!=sorted(set(dates)):
        raise ValueError("Nonchronological sessions")
    history = []
    for d,x,net in rows:
        if not isfinite(x) or (net is not None and not isfinite(net)):
            raise ValueError("Invalid return")
        if len(history)>=WINDOW:
            adaptive = choose(history[-WINDOW:],x)
            yield d,net,dict(adaptive=adaptive,continuation=x>0,reversal=x<0,always=True)
        history.append((x,net))


def attribution(days, key):
    parts = []
    for date,net,choices in days:
        if net is None:
            continue
        if not choices[key]:
            parts.append((0.,0.,0.))
            continue
        saved = news.load(BASE/(date+".json"))
        t = news.stamp(saved["day"],"open")+4*news.MIN
        raw = saved["quotes"]
        outcome = news.result(raw,"NVDA",t,1)
        if outcome["stock_net_pp"] != net:
            raise ValueError("Changed return")
        gross = outcome["price_gap_pp"]
        crossed = raw["last"]["NVDA"]["bp"]/raw["first"]["NVDA"]["ap"]
        fee = 100*crossed*(.999/1.001-1)
        parts.append((gross,net-gross-fee,fee))
    return [round(mean(v),5) for v in zip(*parts)]


def describe(rows):
    days = list(walk(rows))
    print("Eligible",len(days),"missing",sum(y is None for d,y,c in days))
    for k in ("adaptive","continuation","reversal","always"):
        held = [y for d,y,c in days if y is not None and c[k]]
        gaps = [y if c[k] else 0 for d,y,c in days if y is not None]
        if len(gaps)>1:
            print(k,len(held),sum(y>0 for y in held),round(mean(gaps),5),
                  round(mean(sorted(gaps)[:-1]),5),round(mean(sorted(gaps)[1:]),5))
            print("Midpoint, spread, charges",attribution(days,k))
    print("Fingerprint",news.digest(rows))


if __name__=="__main__":
    describe(list(capture()))
