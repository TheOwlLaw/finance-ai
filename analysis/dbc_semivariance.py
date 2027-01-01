"""Does upside dominate squared DBC vs SPY moves before sustained leadership?"""
from math import log, isfinite
from statistics import mean
from analysis.dbc_regime_distance import STEP, early, panel, sample, gap, read


def balance(levels):
    if len(levels) != STEP + 1 or any(not isfinite(x) or x <= 0 for x in levels):
        raise ValueError("Need 22 positive relative closes")
    moves = [log(b/a) for a,b in zip(levels,levels[1:])]
    total = sum(x*x for x in moves)
    return sum(x*abs(x) for x in moves)/total if total else 0.0


def signal(days,bars,i):
    if not STEP < i <= len(days):
        raise ValueError("Invalid cutoff")
    return balance([bars["DBC"][d]["c"]/bars["SPY"][d]["c"] for d in days[i-STEP-1:i]])


def evaluate(days,bars,leaders):
    free = 0
    for i in sorted(leaders):
        if i >= free and i + STEP <= len(days):
            yield days[i],signal(days,bars,i),gap(days,bars,i)
            free = i + STEP


def summary(rows):
    gains = [-g if s < 0 else 0 for _,s,g in rows]
    return dict(n=len(rows), switches=sum(s<0 for _,s,_ in rows),
                correct=sum((s>=0)==(g>0) and g!=0 for _,s,g in rows),
                dbc_wins=sum(g>0 for _,_,g in rows),
                gain_pp=mean(gains), without_best_pp=mean(sorted(gains)[:-1]) if len(rows)>1 else None)


if __name__ == "__main__":
    plan = read("config/paper_trial_v1.json")["strategy"]
    for source in (early,panel):
        days,bars = source(plan["symbols"])
        leaders = sample(days,bars,plan)
        rows = list(evaluate(days,bars,leaders))
        print(days[0],days[-1],summary(rows))
        if source is panel:
            print("since 2023",summary([r for r in rows if r[0]>="2023"]))
            if len(days) in leaders:
                print("latest",signal(days,bars,len(days)))
