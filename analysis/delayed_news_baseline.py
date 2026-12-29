"""Same-clock NVDA controls without conditioning on news availability."""
from statistics import mean, median
from analysis.delayed_news_peers import PEERS, compare, news

BASE = news.ROOT/"same-clock"
NAMES = ["NVDA",*PEERS]


def measure(day, saved):
    t = news.stamp(day,"open")+4*news.MIN
    if saved["day"] != day or t+81*news.MIN > news.stamp(day,"close"):
        raise ValueError("Calendar mismatch")
    raw = saved["bars"]
    gap = news.signal(raw,"NVDA",t)
    rel = gap-mean(news.signal(raw,s,t) for s in PEERS)
    market = news.result(saved["quotes"],"NVDA",t,gap)
    peers = compare(saved["quotes"],t,rel)
    return {"date":day["date"],"SPY":(gap,market.get("price_gap_pp"),market.get("stock_net_pp")),
            "Peers":(rel,peers.get("gap"),peers.get("after_costs"))}


def sample():
    broker,market = news.clients()
    days = broker.calendar("2026-11-01","2026-12-28")[-20:]
    dates = [d["date"] for d in days]
    if (market.feed!="sip" or len(days)!=20 or dates!=sorted(set(dates))
            or dates[-1]!="2026-12-28" or dates[0]!="2026-11-30"):
        raise ValueError("Invalid calendar or feed")
    for day in days:
        path = BASE/(day["date"]+".json")
        t = news.stamp(day,"open")+4*news.MIN
        if not path.exists():
            bars = market.adjusted_minutes_batch(NAMES+["SPY"],t.isoformat(),(t+5*news.MIN).isoformat())
            quotes = dict(first=news.latest(market,t+50*news.MIN,NAMES),
                          last=news.latest(market,t+80*news.MIN,NAMES))
            news.publish(path,dict(day=day,bars=bars,quotes=quotes))
        yield measure(day,news.load(path))


def summarize(rows,key):
    if len(set(r["date"] for r in rows))!=len(rows):
        raise ValueError("Duplicate day")
    valid = [r[key] for r in rows if r[key][1] is not None and r[key][0]!=0]
    groups = {}
    for sign in (-1,1):
        selected = [(y,z) for x,y,z in valid if sign*x>0]
        if selected:
            values = sorted(y for y,z in selected)
            groups[sign] = dict(n=len(values),correct=sum(sign*y>0 for y in values),
                                avg=mean(values),median=median(values),net=mean(z for y,z in selected),
                                omit_one=(mean(values[:-1]),mean(values[1:])) if len(values)>1 else None)
    return groups


PIN = "d125058ac33fe5088328e4fdfa43c12b91190936246406912fac7abb35b07ab8"


def archived(root):
    rows = []
    for path in sorted((root/BASE).glob("*.json")):
        saved = news.load(path)
        rows.append(measure(saved["day"],saved))
    if news.digest(rows)!=PIN:
        raise ValueError("Missing or changed comparison")
    return {key:summarize(rows,key) for key in ("SPY","Peers")}


if __name__=="__main__":
    rows = list(sample())
    print(news.digest(rows))
    for key in ("SPY","Peers"):
        print(key,summarize(rows,key))
