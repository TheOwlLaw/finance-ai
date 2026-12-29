"""Split disclosed basket by prior 21-session performance versus SPY."""
from pathlib import Path
from statistics import mean
from datetime import timedelta
from analysis.disclosed_baseline import prior, BASE, stamp, q
from analysis.disclosed_tracking import LOCK, daily_prices

PIN = "6fda288f3b27bfe1b60df552ab006b325363b929d28263e93e5f9ae706b9d616"


def split(days, prices, cutoff, names):
    i = days.index(cutoff)
    if i<21 or days!=sorted(set(days)):
        raise ValueError("Invalid history")
    def growth(s):
        return prices[s][cutoff]["c"]/prices[s][days[i-21]]["c"]
    benchmark = growth("SPY")
    return {label:[s for s in names if (growth(s)>benchmark)==ahead]
            for label,ahead in (("Ahead",True),("Behind or tied",False))}


def measure(groups,entry,end,raw):
    rows = {}
    for label,names in groups.items():
        if not names:
            continue
        result = q.replay(names,entry,end,raw)
        rows[label] = dict(count=len(names),entered=result["entered"],
                           gap=result["gap_pp"] if result["entered"] else None)
    return rows


def paired(history):
    gaps = [d["Ahead"]["gap"]-d["Behind or tied"]["gap"] for d in history
            if all(d.get(k,{}).get("gap") is not None for k in ("Ahead","Behind or tied"))]
    return dict(days=len(gaps),wins=sum(g>0 for g in gaps),gap=mean(gaps) if gaps else None)


def report(root):
    data = q.load(root/LOCK.with_name("tracking.json"))
    if q.digest(data)!=PIN:
        raise ValueError("Changed history")
    days = data["days"]
    prices = {s:daily_prices(v) for s,v in data["raw"].items()}
    fixed = split(days,prices,"2026-12-22",q.NAMES)
    history = []
    for row in prior(root):
        saved = q.load(root/BASE/(row["date"]+".json"))
        day = saved["day"]
        cutoff = days[days.index(row["date"])-1]
        groups = split(days,prices,cutoff,q.NAMES)
        history.append(measure(groups,stamp(day,"open")+timedelta(minutes=7),
                               stamp(day,"close")-timedelta(seconds=5),saved["raw"]))
    outcome = q.report(root)
    current = {}
    if outcome["status"]=="measured":
        current = measure(fixed,q.ENTRY,q.END,q.load(root/q.OUT)["raw"])
    rows = []
    for label,names in fixed.items():
        scores = [d[label]["gap"] for d in history if label in d and d[label]["gap"] is not None]
        today = current.get(label,{})
        rows.append({"Prior trend":label,"December 29 stocks":", ".join(names),
                     "Earlier days":len(scores),"Earlier wins":sum(x>0 for x in scores),
                     "Earlier mean (pp)":round(mean(scores),4) if scores else None,
                     "Entered":today.get("entered"),"December 29 gap (pp)":today.get("gap")})
    return rows,paired(history)


if __name__=="__main__":
    print(report(Path.cwd()))
