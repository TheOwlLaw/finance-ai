"""Test prior-session volatility against the early SPY signal on matched observations."""
from statistics import mean,stdev
from math import isfinite
from analysis.dbc_ridge import panel
from analysis.spy_early_risk import history, forecast


def volatility(days,bars):
    if len(days)!=20 or sorted(set(days))!=days:
        raise ValueError("Expected 20 distinct prior sessions")
    def growth(s,d):
        row = bars[s][d]
        if not all(isfinite(row[k]) and row[k]>0 for k in ("o","c")):
            raise ValueError("Invalid daily price")
        return row["c"]/row["o"]
    return stdev(100*(growth("DBC",d)-growth("SPY",d)) for d in days)


def features(days,bars,blocks):
    pos = {d:i for i,d in enumerate(days)}
    result = {}
    for _,rows in blocks:
        for d,_,_ in rows:
            i = pos[d]
            if i<20 or d in result:
                raise ValueError("Missing history or duplicate session")
            result[d] = volatility(days[i-20:i],bars)>=1
    return result


def compare(blocks,flags):
    early,vol,joint = [],[],[]
    for label,rows in blocks:
        if not rows or (early and rows[0][0]<=early[-1][0]):
            raise ValueError("Overlapping or empty periods")
        if len(early)>=50:
            for day,x,y in rows:
                base,p = forecast(early,x)
                v = forecast(vol,flags[day])[1]
                both = forecast(joint,(x,flags[day]))[1]
                yield label,day,[(z-y)**2 for z in (base,p,v,both)]
        early.extend(rows)
        vol.extend((d,flags[d],y) for d,x,y in rows)
        joint.extend((d,(x,flags[d]),y) for d,x,y in rows)


def recent(days):
    from analysis.dbc_ridge import clients,load,store,CACHE
    from analysis.spy_early_risk import block
    path = CACHE.with_name("spy-volatility-dec28.json")
    if not path.exists():
        broker,market = clients()
        if market.feed!="sip":
            raise ValueError("Expected SIP")
        sessions = broker.calendar(days[-21],days[-1])
        raw = market.adjusted_minutes_batch(["DBC","SPY"],days[-21],days[-1]+"T23:59:59Z")
        store(path,dict(sessions=sessions,data=raw))
    saved = load(path)
    if [d["date"] for d in saved["sessions"]]!=days[-21:]:
        raise ValueError("Calendar mismatch")
    return list(block(saved))


if __name__=="__main__":
    days,bars = panel(["DBC","SPY"])
    blocks = history()
    flags = features(days,bars,blocks)
    scores = list(compare(blocks,flags))
    for label in ("leader","quarter","all"):
        rows = [r for k,d,r in scores if k==label or label=="all"]
        print(label,len(rows),[round(mean(values),6) for values in zip(*rows)])
    current = volatility(days[-20:],bars)
    past = [(d,flags[d],y) for _,rows in blocks for d,x,y in rows]
    print(days[-1],current,forecast(past,current>=1))

    check = recent(days)
    full = blocks+[("recent",check)]
    scores = [r for k,d,r in compare(full,features(days,bars,full)) if k=="recent"]
    print(days[-20],len(check),sum(y for _,_,y in check),[round(mean(col),6) for col in zip(*scores)])
