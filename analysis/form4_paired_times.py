"""Change one quote boundary at a time without changing any eligibility limits."""
from collections import Counter
from datetime import timedelta
from pathlib import Path
from analysis.form4_constraints import screens, audit, point_reason
from analysis.form4_midmorning import clients, latest, normalize, load, OUT, NAMES
from analysis.forecast_watch import publish
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import digest


def fetch(root,market,when,names):
    legacy = root/OUT/when.strftime("%Y%m%d-%H%M.json")
    if names==NAMES and legacy.exists():
        path = legacy
    else:
        path = root/OUT/"paired"/(when.strftime("%Y%m%d-%H%M-")+digest(names)+".json")
    if not path.exists():
        publish(path,dict(when=when.isoformat(),feed="sip",symbols=names,quotes=latest(market,when,names)))
    data = load(path)
    if (data["when"]!=when.isoformat() or data["feed"]!="sip" or data["symbols"]!=names
            or set(data["quotes"])-set(names+["SPY"])):
        raise ValueError("Changed quote inputs")
    return {s:normalize(data["quotes"].get(s)) for s in names+["SPY"]}


def compare(prior,evidence,quotes):
    counts = Counter()
    for s,data in evidence.items():
        audit(s,**data,calendar=prior)
        passes = Counter()
        for day,session in prior.items():
            opening,close = stamp(session,"open"),stamp(session,"close")
            old = data["days"][day]
            reasons = [point_reason(pair,s,t) for pair,t in (
                (old["Entry"],opening+timedelta(minutes=5)),
                (quotes[day][0],opening+timedelta(hours=1)),
                (old["Exit"],close-timedelta(seconds=5)),
                (quotes[day][1],close-timedelta(minutes=10)))]
            for label,reason in zip(("open","later","close","earlier"),reasons):
                counts[label+"_"+reason] += 1
            for key,i,j in (("original",0,2),("later_entry",1,2),("earlier_exit",0,3),("both",1,3)):
                if reasons[i]==reasons[j]=="pass":
                    passes[key] += 1
        for key,n in passes.items():
            counts[key] += n
            if n>=3 and data["asset"]["fractionable"] and data["asset"]["tradable"]:
                counts[key+"_qualified"] += 1
    return counts


def run(root,market):
    total = Counter()
    for day,prior,evidence in screens(root):
        if not evidence:
            continue
        names = sorted(evidence)
        quotes = {date:[fetch(root,market,t,names) for t in (
            stamp(session,"open")+timedelta(hours=1),stamp(session,"close")-timedelta(minutes=10))]
            for date,session in prior.items()}
        counts = compare(prior,evidence,quotes)
        print(day,counts,flush=True)
        total.update(counts)
    print("Total",total)


if __name__=="__main__":
    run(Path.cwd(),clients()[1])
