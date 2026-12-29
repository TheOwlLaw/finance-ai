"""Does the timing of QQQ's relative performance predict its next 21 sessions?"""
from math import prod
from statistics import fmean, median

from analysis.relative_learning import Learner, early, recent, read, simulate

STEP = 21
NAMES = ("QQQ","SPY")


def state(days, bars, i):
    if not 64 <= i <= len(days):
        raise ValueError("Need 64 prior sessions")
    def components(s):
        rows = [bars[s][d] for d in days[i-64:i]]
        night = prod(b["o"]/a["c"] for a,b in zip(rows,rows[1:]))
        day = prod(b["c"]/b["o"] for b in rows[1:])
        return night, day
    return tuple(q>s for q,s in zip(components("QQQ"),components("SPY")))


def outcome(days, bars, i):
    return {s:bars[s][days[i+STEP-1]]["c"]/bars[s][days[i]]["o"] for s in NAMES}


def fit(days, bars):
    models = [Learner(NAMES) for _ in range(STEP)]
    entries = [i for i in range(127,len(days)-STEP+1) if days[i]>="2007"]
    for offset,i in enumerate(entries):
        models[offset%STEP].observe(state(days,bars,i),outcome(days,bars,i))
    return models


def predict(models, days, bars, lag=4):
    if lag < 0 or len(models)!=STEP or days != sorted(set(days)):
        raise ValueError("Invalid forecast grid")
    prior = fmean(m.predict(None)["QQQ"][1] for m in models)
    for i in range(127,len(days)-STEP+1):
        j = i-STEP-lag
        if j >= 127:
            models[(j-127)%STEP].observe(state(days,bars,j),outcome(days,bars,j))
        key = state(days,bars,i)
        conditional, pooled = map(fmean,zip(*(m.predict(key)["QQQ"] for m in models)))
        returns = outcome(days,bars,i)
        yield i, key, (conditional,pooled,prior), returns["QQQ"]>returns["SPY"]


def evaluate(rows, days, bars, cost):
    runs = []
    for offset in range(STEP):
        batch = rows[offset::STEP]
        window = days[batch[0][0]:batch[-1][0]+STEP]
        schedule = {days[i]:("QQQ" if probs[0]>.55 else "SPY",1.) for i,_,probs,_ in batch}
        model = simulate(window,bars,schedule,cost)
        controls = [simulate(window,bars,{window[0]:(s,1.)},cost) for s in NAMES]
        runs.append((model,*controls))
    for k,s in enumerate(NAMES,1):
        gaps = [100*(r[0][0]-r[k][0]) for r in runs]
        print(cost,s,"better",sum(x>1e-9 for x in gaps),"median cumulative pp",median(gaps),
              "median drawdown change pp",median(100*(r[0][1]-r[k][1]) for r in runs))


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    train = early(strategy["symbols"])
    days,bars = recent(strategy)
    if train[0][-1] >= days[0]:
        raise ValueError("Overlapping panels")
    rows = list(predict(fit(*train),days,bars))
    print(days[rows[0][0]],days[rows[-1][0]],len(rows))
    for k in range(3):
        print(k,"Brier",fmean((p[k]-win)**2 for _,_,p,win in rows),
              "QQQ entries",sum(p[k]>.55 for _,_,p,_ in rows))
    for key in sorted({r[1] for r in rows}):
        group = [r for r in rows if r[1]==key]
        print(key,len(group),fmean(r[2][0] for r in group),fmean(r[3] for r in group))
    for choice in (True,False):
        subset = [r for r in rows if (r[2][0]>.55)==choice]
        print("Picked QQQ",choice,"realized QQQ wins",fmean(r[3] for r in subset))
    for cost in (0,10,30):
        evaluate(rows,days,bars,cost)
