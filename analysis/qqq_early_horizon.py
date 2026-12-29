"""Compare 07:35 relative weakness with the next 21 regular sessions."""
from statistics import mean,median
from math import isfinite
from analysis.qqq_early import ROOT,FUNDS,MIN,index,load,relative,stamp
from analysis.dbc_start_bounds import bounds
from analysis.dbc_ridge import panel,read


def windows(days,bars,minutes):
    for i in range(1,len(days)-20):
        d = days[i]
        opening = stamp(d,"open")
        entry,end = d["date"],days[i+20]["date"]
        signal = relative(minutes,stamp(days[i-1],"close")-MIN,opening-116*MIN,"c")
        start = opening+5*MIN
        def growth(s,delayed):
            price = minutes[s][start]["o"] if delayed else bars[s][entry]["o"]
            close = bars[s][end]["c"]
            if not all(isfinite(v) and v>0 for v in (price,close)):
                raise ValueError("Invalid price")
            return close/price
        def gap(delayed):
            return 100*(growth("QQQ",delayed)-growth("SPY",delayed))*.999/1.001
        yield dict(entry=entry,end=end,signal=signal,opening=gap(False),
                   delayed=gap(True) if all(start in minutes[s] for s in FUNDS) else None)


def archive():
    dates,bars = panel(read("config/paper_trial_v1.json")["strategy"]["symbols"])
    days = []
    minutes = {s:{} for s in FUNDS}
    for path in sorted(ROOT.glob("*.json")):
        group = load(path)
        if days and days[-1]!=group["days"][0]:
            raise ValueError("Missing calendar block")
        days.extend(group["days"][1 if days else 0:])
        for s in FUNDS:
            for t,r in index(group["bars"][s]).items():
                if minutes[s].setdefault(t,r)!=r:
                    raise ValueError("Conflicting minute bars")
    if [d["date"] for d in days]!=[d for d in dates if d>="2026-01-02"]:
        raise ValueError("Calendar mismatch")
    return list(windows(days,bars,minutes))


def matched(rows,field):
    groups = {}
    for r in rows:
        if r["signal"] is None or r[field] is None:
            continue
        weak,other = groups.setdefault(r["entry"][:7],([],[]))
        (weak if r["signal"]<=-.18 else other).append(r[field])
    return {month:mean(a)-mean(b) for month,(a,b) in groups.items() if a and b}


if __name__=="__main__":
    rows = archive()
    print(len(rows),rows[0]["entry"],rows[-1]["entry"],sum(r["signal"] is None for r in rows))
    for name,match in (("all",lambda x:True),("behind",lambda x:x<0),
                       ("ahead",lambda x:x>0),("weak",lambda x:x<=-.18)):
        group = [r for r in rows if r["signal"] is not None and match(r["signal"])]
        for field in ("opening","delayed"):
            scored = [r for r in group if r[field] is not None]
            vals = [r[field] for r in scored]
            print(name,field,len(vals),sum(x>0 for x in vals),round(mean(vals),3),round(median(vals),3),
                  bounds(scored,lambda r:r[field]))

    for field in ("opening","delayed"):
        diffs = list(matched(rows,field).values())
        print(field,"month matched",len(diffs),sum(v>0 for v in diffs),round(mean(diffs),3))
