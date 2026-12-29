"""How often does a QQQ plurality lack majority support?"""
from statistics import mean,median
from analysis.dbc_start_bounds import bounds
from analysis.selector_votes import BLOCKS,calls,early,panel,read,votes,plurality

STEP = 21


def category(ballot):
    if len(ballot)!=STEP:
        raise ValueError("Incomplete vote")
    if plurality(ballot)!="QQQ":
        return None
    return "majority" if ballot.count("QQQ")>STEP//2 else "split"


def cases(grid,bars,daily):
    for i in range((BLOCKS+1)*STEP-1,len(grid)-STEP+1):
        ballot = [daily[j] for j in range(i-STEP+1,i+1)]
        group = category(ballot)
        if group is None:
            continue
        def growth(s):
            return bars[s][grid[i+STEP-1]]["c"]/bars[s][grid[i]]["o"]
        yield dict(i=i,entry=grid[i],end=grid[i+STEP-1],group=group,n=ballot.count("QQQ"),
                   gap=100*(growth("QQQ")-growth("SPY"))*.999/1.001)


def disjoint(rows):
    available = 0
    for row in rows:
        if row["i"]>=available:
            yield row
            available = row["i"]+STEP


def summarize(rows):
    gaps = [row["gap"] for row in rows]
    return (len(gaps),sum(v>1e-10 for v in gaps),round(mean(gaps),3),round(median(gaps),3)) if gaps else (0,)


if __name__=="__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for source in (early,panel):
        days,bars = source(strategy["symbols"])
        picks = dict(calls(days,bars,strategy))
        grid = [d for d in picks if d>="2007"]
        daily = dict(votes(grid,bars,picks,STEP,10))
        rows = list(cases(grid,bars,daily))
        print(days[-1])
        for label in ("split","majority"):
            sample = [r for r in rows if r["group"]==label]
            separate = list(disjoint(sample))
            print(label,summarize(sample),summarize(separate))
            print(bounds(sample,lambda r:r["gap"]))
            if label=="split":
                print([(r["entry"],r["n"],round(r["gap"],2)) for r in separate])
                print("nine votes",summarize([r for r in sample if r["n"]==9]))
