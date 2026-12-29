"""Paired same-session chip exits at fixed times. Research only."""
from time import sleep
from analysis.news_filter_controls import SAMPLES, n
from analysis.news_exits import compare

BASE = n.ROOT/"chip-exits"


def sample(index, market=None):
    folder,names,offset,pin = SAMPLES[index]
    data = [n.load(p) for p in sorted(folder.glob("*.json"))]
    if n.digest(data)!=pin:
        raise ValueError("Changed archive")
    for d in data:
        day = d["day"]
        start = n.stamp(day,"open")+offset*n.MIN
        end = n.stamp(day,"close")-10*n.MIN
        path = BASE/(day["date"]+".json")
        if not path.exists() and market is not None:
            last = n.latest(market,end,names)
            n.publish(path,dict(day=day,names=names,last=last))
            sleep(1)
        saved = n.load(path)
        if saved["day"]!=day or saved["names"]!=names:
            raise ValueError("Changed session or symbols")
        raw = dict(entry=d["quotes"]["first"],short=d["quotes"]["last"],long=saved["last"])
        for s in names:
            x = round(n.signal(d["bars"],s,start),4)
            result = compare(s,start+50*n.MIN,start+80*n.MIN,end,raw)
            yield day["date"],s,x,result


def report(records,sign):
    from statistics import mean
    days = {}
    missed = picks = 0
    for day,s,x,result in records:
        take = sign*x>.20
        if result is None:
            missed += take
            continue
        picks += take
        days.setdefault(day,[]).append((take,result))
    if not days:
        return None
    daily = []
    weights,sector = [],[]
    for group in days.values():
        short,late = [mean(r[key] if take else 0 for take,r in group)
                      for key in ("short","long")]
        weights.append(mean(take for take,_ in group))
        sector.append(mean(r["long"] for _,r in group))
        baseline = weights[-1]*sector[-1]
        daily.append((short,late,late-short,late-baseline))
    before,after,change,selection = map(mean,zip(*daily))
    mixed = sum(0<sum(k for k,_ in g)<len(g) for g in days.values())
    def omit(i):
        values = sorted(day[i] for day in daily)
        return (mean(values[:-1]),mean(values[1:])) if len(values)>1 else None
    constant = mean(weights)*mean(sector)
    timing_omissions = []
    if len(days)>1:
        for i in range(len(days)):
            w = weights[:i]+weights[i+1:]
            v = sector[:i]+sector[i+1:]
            timing_omissions.append(mean(a*b for a,b in zip(w,v))-mean(w)*mean(v))
    return dict(omit_timing=(min(timing_omissions),max(timing_omissions)) if timing_omissions else None,
                weight=mean(weights),constant=constant,timing=after-selection-constant,days=len(days),paired=sum(map(len,days.values())),picks=picks,missed=missed,
                short=before,late=after,change=change,selection=selection if mixed else None,
                improved=sum(d[2]>0 for d in daily),worse=sum(d[2]<0 for d in daily),
                omit_late=omit(1),omit_change=omit(2))


if __name__=="__main__":
    import sys
    market = n.clients()[1] if "--capture" in sys.argv else None
    for index in (1,0):
        records = list(sample(index,market))
        for sign in (1,-1):
            print(index,sign,report(records,sign))
