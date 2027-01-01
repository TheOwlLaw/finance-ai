"""Does relative overnight strength persist after delayed opening prints arrive?"""
from statistics import mean
from math import prod
from analysis.dbc_daytime import ROOT, load, stamp, parse_timestamp, MIN, isfinite


def exit_time(series,day):
    for offset in range(10,5,-1):
        at = stamp(day,"close")-offset*MIN
        if all(at in stream for stream in series.values()):
            return at
    raise ValueError("Unobservable exit")


def observations(saved):
    days = saved["sessions"]
    if len(days)!=21 or [d["date"] for d in days]!=sorted({d["date"] for d in days}):
        raise ValueError("Expected 21 ordered sessions")
    series = {}
    for s in ("DBC","SPY"):
        rows = saved["data"][s]
        series[s] = {parse_timestamp(b["t"]):float(b["o"]) for b in rows}
        if len(series[s])!=len(rows) or None in series[s]:
            raise ValueError("Invalid timestamp")
    for prior,day in zip(days,days[1:]):
        opening = stamp(day,"open")
        times = (stamp(prior,"close")-MIN,opening,opening+21*MIN)
        if any(t not in series[s] for s in series for t in times):
            continue
        times += (exit_time(series,day),)
        def moves(s):
            a,b,c,d = [series[s][t] for t in times]
            if not all(isfinite(v) and v>0 for v in (a,b,c,d)):
                raise ValueError("Invalid price")
            return b/a,d/c
        x,y = moves("DBC")
        a,b = moves("SPY")
        yield day["date"],x-a,y-b


def summarize(blocks):
    rows = [r for block in blocks for r in block]
    if len({d for d,_,_ in rows})!=len(rows):
        raise ValueError("Repeated date")
    for sign in (1,-1):
        values = [100*y for _,x,y in rows if sign*x>0]
        print(sign,len(values),round(mean(values),4),sum(y>0 for y in values))
    for cost in (0,2,10):
        def gain(block):
            factor = (10000-cost)/(10000+cost)
            return mean(100*(factor*y if x>0 else 0) for _,x,y in block)
        print("equal-cost daily SPY comparison",cost,round(mean(map(gain,blocks)),4),
              "winning blocks",sum(gain(b)>0 for b in blocks),len(blocks))
    diffs = [mean(y for _,x,y in block if x>0)-mean(y for _,x,y in block if x<0)
             for block in blocks if any(x>0 for _,x,y in block) and any(x<0 for _,x,y in block)]
    print("within-block difference",len(diffs),round(100*mean(diffs),4),sum(d>0 for d in diffs))


def passive(saved,cost):
    """Hold cash on skipped days. Compare with one SPY position through the block."""
    signals = {d:x for d,x,_ in observations(saved)}
    sessions = saved["sessions"]
    px = {s:{parse_timestamp(b["t"]):float(b["o"]) for b in saved["data"][s]} for s in ("DBC","SPY")}
    factor = (10000-cost)/(10000+cost)
    moves = []
    for prior,day in zip(sessions,sessions[1:]):
        entry = stamp(day,"open")+21*MIN
        if day["date"] not in signals:
            continue
        exit_at = exit_time(px,day)
        if signals[day["date"]]>0:
            moves.append(px["DBC"][exit_at]/px["DBC"][entry]*factor)
    spy = px["SPY"][stamp(sessions[-1],"close")-10*MIN]/px["SPY"][stamp(sessions[1],"open")+21*MIN]*factor
    return 100*(prod(moves)-spy)


def other():
    from analysis.dbc_daytime import clients,store
    broker,market = clients()
    if market.feed!="sip":
        raise ValueError("Expected SIP")
    folder = ROOT.with_name("dbc-overnight-unselected")
    folder.mkdir(exist_ok=True,parents=True)
    for year in (2023,2024,2025):
        for month in (1,4,7,10):
            day = f"{year}-{month:02}-01"
            path = folder/(day+".json")
            if not path.exists():
                sessions = broker.calendar(day,f"{year}-{month+1:02}-28")[:21]
                data = market.adjusted_minutes_batch(["DBC","SPY"],day,sessions[-1]["date"]+"T23:59:59Z")
                store(path,dict(sessions=sessions,data=data))
            yield load(path)


def benchmark(samples):
    for cost in (0,2,10):
        gaps = [passive(saved,cost) for saved in samples]
        print("passive SPY",cost,round(mean(gaps),4),sum(v>0 for v in gaps),len(gaps))


if __name__=="__main__":
    blocks = [list(observations(load(path))) for path in sorted(ROOT.glob("*.json"))]
    if len(blocks)!=11 or not all(blocks):
        raise ValueError("Missing study periods")
    print("available",list(map(len,blocks)))
    summarize(blocks)
    summarize(blocks[-4:])
    outside = list(other())
    summarize([list(observations(s)) for s in outside])
    benchmark(outside)
    benchmark([load(path) for path in sorted(ROOT.glob("*.json"))])
