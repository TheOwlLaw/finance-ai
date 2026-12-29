"""Matched DBC asks for fresh rotation buys after weak peer readings."""
from statistics import mean, median
from analysis.peer_cost import inputs, Path, load
from analysis.purchase_quotes import normalize, point_reason
from analysis.form4_midmorning import latest
from analysis.delayed_news import clients, MIN, stamp, publish

ROOT = Path("research_runs/peer-entry-v1")


def fresh(grid, picks, step):
    for i,t in enumerate(grid):
        if picks[t]=="DBC" and (i<step or picks[grid[i-step]]!="DBC"):
            yield t


def measure(times, raw):
    asks = []
    for t,q in zip(times,raw,strict=True):
        pair = {s:normalize(q.get(s)) for s in ("DBC","SPY")}
        reason = point_reason(pair,"DBC",t)
        if reason!="pass":
            return reason
        asks.append(pair["DBC"]["ask"])
    early, late = asks
    return 100*(early/late-1)


def main():
    picks,flags,bars,step = inputs()
    broker,market = clients()
    cal = {r["date"]:r for r in broker.calendar("2016-07-01","2026-12-28")}
    for a,z in [("2016","2022"),("2022","2027")]:
        dates = list(fresh([t for t in picks if a<=t<z],picks,step))
        checked = {}
        for flag in [True,False]:
            gaps = []
            for t in dates:
                if (t in flags)!=flag:
                    continue
                row = bars["DBC"][t]
                gaps.append(100*(row["o"]/row["c"]-1))
                if not flag:
                    continue
                d = t[:10]
                day = cal[d]
                times = [stamp(day,"open")+5*MIN,stamp(day,"close")-10*MIN]
                path = ROOT/(d+".json")
                if not path.exists():
                    publish(path,[latest(market,v,["DBC"]) for v in times])
                checked[d] = measure(times,load(path))
            print(a,flag,len(gaps),mean(gaps),median(gaps),flush=True)
        print(checked,flush=True)
        valid = [v for v in checked.values() if isinstance(v,float)]
        if valid:
            print(len(valid),mean(valid),median(valid),sum(v>0 for v in valid),flush=True)


if __name__=="__main__":
    main()
