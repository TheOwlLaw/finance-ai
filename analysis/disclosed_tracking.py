"""Check intraday sector tracking without using the evaluation day's prices to pick peers."""
from pathlib import Path
from statistics import mean
from analysis.disclosed_sectors import LOCK, peers, q
from analysis.purchase_sectors import FUNDS, daily_prices, peer


def errors(date, prices, picks):
    def move(s):
        bar = prices[s][date]
        return 100*(bar["c"]/bar["o"]-1)
    target = mean(move(s) for s in picks)
    return abs(target-move("SPY")),abs(target-mean(move(f or "SPY") for f in picks.values()))


def summarize(rows):
    if not rows:
        raise ValueError("No sessions")
    return dict(days=len(rows),spy=mean(a for a,b in rows),sector=mean(b for a,b in rows),
                closer=sum(b<a for a,b in rows))


def report(root):
    fixed = peers(root)
    path = root/LOCK.with_name("tracking.json")
    if not path.exists():
        broker,market = q.clients()
        if market.feed!="sip":
            raise ValueError("Expected SIP")
        days = [d["date"] for d in broker.calendar("2026-04-01","2026-12-28")][-148:]
        raw = market.daily_bars_batch(sorted(q.NAMES+FUNDS+["SPY"]),days[0],days[-1]+"T23:59:59Z")
        q.publish(path,dict(days=days,raw=raw))
    data = q.load(path)
    days = data["days"]
    prices = {s:daily_prices(v) for s,v in data["raw"].items()}
    if (len(days)!=148 or days!=sorted(set(days)) or days[-1]!="2026-12-28"
            or days[-22:]!=q.load(root/LOCK)["history"]["days"]
            or any(set(prices[s])!=set(days) for s in [*fixed,*FUNDS,"SPY"])):
        raise ValueError("Incomplete tracking history")
    rows = []
    for day in days[22:]:
        picks = {s:peer(days,prices,day,s,21)[0] for s in fixed}
        rows.append(errors(day,prices,picks))
    return dict(rolling=summarize(rows),
                blocks=[summarize(rows[i:i+21]) for i in range(0,len(rows),21)],
                earlier=summarize([errors(day,prices,fixed) for day in days[:-22]]))


if __name__=="__main__":
    print(report(Path.cwd()))
