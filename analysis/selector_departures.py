"""Isolate the selector's consecutive departures from QQQ, including switching costs."""
from math import prod,isclose
from statistics import median
from analysis.selector_horizon import BLOCKS,calls,early,panel,read,simulate,votes,orders
from analysis.rotation_placebo import wealth


def excursions(labels):
    start = None
    for i,s in enumerate([*labels,"QQQ"]):
        if s!="QQQ" and start is None:
            start = i
        if s=="QQQ" and start is not None:
            yield start,i
            start = None


def attribute(days,bars,labels,step,fee):
    def value(targets):
        return wealth(days,bars,targets,step,fee)
    actual = value(labels)
    passive = value(["QQQ"]*len(labels))
    factors = []
    for a,b in excursions(labels):
        alternative = labels[:a]+["QQQ"]*(b-a)+labels[b:]
        factors.append(actual/value(alternative))
    if not isclose(prod(factors),actual/passive,rel_tol=1e-10):
        raise ValueError("Contributions do not reconcile")
    return dict(blocks=len(labels),qqq=labels.count("QQQ"),runs=len(factors),
                wins=sum(f>1 for f in factors),gap=100*(actual/passive-1),
                omit=100*(actual/passive/max(factors,default=1)-1),
                median_run=100*(median(factors)-1) if factors else None)


def replay(days,bars,strategy,fee):
    picks = dict(calls(days,bars,strategy))
    grid = [d for d in picks if d>="2007"]
    daily = dict(votes(grid,bars,picks,21,fee))
    first = BLOCKS*21+20
    for i in range(first,first+21):
        length = (len(grid)-i)//21*21
        schedule = orders(grid,picks,daily,i,length,21)
        window = grid[i:i+length]
        labels = [s for s,_ in schedule.values()]
        books = simulate(window,bars,schedule,fee)
        active = books["base"]
        passive = simulate(window,bars,{window[0]:("QQQ",False)},fee)["base"]
        check = active["net"]
        if not isclose(wealth(window,bars,labels,21,fee),1+check,rel_tol=1e-10):
            raise ValueError("Daily replay mismatch")
        yield dict(attribute(window,bars,labels,21,fee),
                   spy_relief=100*(active["drawdown"]-books["spy"]["drawdown"]),
                   relief=100*(active["drawdown"]-passive["drawdown"]))


if __name__=="__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for source in (early,panel):
        days,bars = source(strategy["symbols"])
        for fee in (10,30):
            rows = list(replay(days,bars,strategy,fee))
            print(days[-1],fee,{k:round(median(row[k] for row in rows),4) for k in rows[0]},
                  "ahead",sum(r["gap"]>0 for r in rows),"without best",sum(r["omit"]>0 for r in rows),"smaller drawdown",sum(r["relief"]>1e-10 for r in rows),"vs SPY",sum(r["spy_relief"]>1e-10 for r in rows),flush=True)
