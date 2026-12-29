from pathlib import Path
from datetime import timedelta
from math import isfinite
from statistics import mean,median
from analysis.forecast_watch import publish
from finance_ai.afternoon_breadth import load
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import stamp
from finance_ai.timeutils import parse_timestamp

ROOT = Path("research_runs/qqq-early-v1")
FUNDS = ("QQQ","SPY")
MIN = timedelta(minutes=1)


def collect():
    broker,market = clients()
    days = broker.calendar("2026-01-02","2026-12-28")
    if market.feed!="sip" or days[-1]["date"]!="2026-12-28":
        raise ValueError("Unexpected history")
    for start in range(0,len(days)-1,21):
        group = days[start:start+22]
        path = ROOT/(group[0]["date"]+".json")
        if path.exists():
            continue
        raw = market.adjusted_minutes_batch(FUNDS,(stamp(group[0],"close")-MIN).isoformat(),
                                            stamp(group[-1],"close").isoformat())
        keep = {stamp(group[0],"close")-MIN}
        for day in group[1:]:
            keep.update((stamp(day,"open")-116*MIN,stamp(day,"open")+5*MIN,stamp(day,"close")-MIN))
        bars = {s:[r for r in raw[s] if parse_timestamp(r["t"]) in keep] for s in FUNDS}
        publish(path,dict(days=group,bars=bars))
        print(path,flush=True)


def index(rows):
    bars = {parse_timestamp(r["t"]):r for r in rows}
    if None in bars or len(rows)!=len(bars):
        raise ValueError("Bad timestamps")
    return bars


def relative(bars,a,b,field):
    if any(t not in bars[s] for s in FUNDS for t in (a,b)):
        return None
    def ratio(s):
        x,y = float(bars[s][a][field]),float(bars[s][b]["c"])
        if not all(isfinite(v) and v>0 for v in (x,y)):
            raise ValueError("Invalid trade")
        return y/x
    return 100*(ratio("QQQ")-ratio("SPY"))


def sample(data):
    bars = {s:index(data["bars"][s]) for s in FUNDS}
    days = data["days"]
    for prior,day in zip(days,days[1:]):
        opening = stamp(day,"open")
        signal = relative(bars,stamp(prior,"close")-MIN,opening-116*MIN,"c")
        outcome = relative(bars,opening+5*MIN,stamp(day,"close")-MIN,"o")
        yield day["date"],signal,None if outcome is None else outcome*.999/1.001


def summary(rows):
    for label,match in (("behind",lambda x:x<0),("ahead",lambda x:x>0),
                        ("down 0.18pp or more",lambda x:x<=-.18)):
        gaps = [y for d,x,y in rows if x is not None and y is not None and match(x)]
        if gaps:
            print(label,len(gaps),sum(y>0 for y in gaps),round(mean(gaps),3),round(median(gaps),3),
                  "ex best",round(mean(sorted(gaps)[:-1]),3) if len(gaps)>1 else None)


if __name__=="__main__":
    collect()
    rows = []
    last = None
    for path in sorted(ROOT.glob("*.json")):
        data = load(path)
        if last and last!=data["days"][0]:
            raise ValueError("Gap in calendar")
        last = data["days"][-1]
        rows.extend(sample(data))
    if [r[0] for r in rows]!=sorted(set(r[0] for r in rows)) or last["date"]!="2026-12-28":
        raise ValueError("Invalid sample")
    print("days",len(rows),"no signal",sum(x is None for d,x,y in rows),"no outcome",sum(y is None for d,x,y in rows))
    summary(rows)
    for first in (True,False):
        summary([r for r in rows if (r[0]<"2026-07-01")==first])
