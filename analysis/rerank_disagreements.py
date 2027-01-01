"""Attribute the reranking difference to complete holding intervals, including turnover."""
from collections import Counter
from math import fsum, log, expm1, isclose
from statistics import median
from analysis.leader_rerank import decisions, early, panel, read, simulate


def contributions(grid,bars,picks,bps):
    if not grid or len(grid)%21 or not 0<=bps<10000:
        raise ValueError("Expected complete rotations and valid costs")
    fee = bps/10000
    previous = [None,None]
    rows = []
    for i in range(0,len(grid),21):
        day = grid[i]
        end = grid[i+21] if i+21<len(grid) else None
        changes = []
        for leg,s in enumerate(picks[day][:2]):
            # Mark at the next opening before its turnover, or liquidate at final close.
            growth = 1.
            if s!=previous[leg]:
                if previous[leg]:
                    growth *= 1-fee
                if s:
                    growth /= 1+fee
            if s:
                target = bars[s][end]["o"] if end is not None else bars[s][grid[-1]]["c"]*(1-fee)
                growth *= target/bars[s][day]["o"]
            changes.append(log(growth))
            previous[leg] = s
        rows.append((day,changes[1]-changes[0]))
    def wealth(k):
        schedule = {d:(picks[d][k],False) for d in grid[::21]}
        return 1+simulate(grid,bars,schedule,bps)["base"]["net"]
    if not isclose(fsum(v for _,v in rows),log(wealth(1)/wealth(0)),abs_tol=1e-10):
        raise ValueError("Attribution did not match original replay")
    return rows


def audit(days,bars,picks,bps):
    totals = []
    best = Counter()
    for offset in range(21):
        grid = days[offset:offset+21*((len(days)-offset)//21)]
        rows = contributions(grid,bars,picks,bps)
        day,value = max(rows,key=lambda row:row[1])
        if value>0:
            best[tuple(picks[day][:2])] += 1
        changes = [v for _,v in rows]
        different = [v for d,v in rows if picks[d][0]!=picks[d][1]]
        total = fsum(changes)
        totals.append((len(different),sum(v>0 for v in different),
                       total,total-max(0.,max(changes)),total-min(0.,min(changes))))
    for i,col in enumerate(zip(*totals)):
        print(median(col) if i<2 else (round(100*expm1(median(col)),3),sum(v>1e-10 for v in col)),end=" ")
    print(best.most_common(2),flush=True)


if __name__=="__main__":
    plan = read("config/paper_trial_v1.json")["strategy"]
    for source in (early,panel):
        days,bars = source(plan["symbols"])
        picks = dict(decisions(days,bars,plan))
        picks.pop(None)
        for start,end in (("2006","2017"),("2017","2023"),("2023","2027")):
            grid = [d for d in picks if start<=d<end]
            if grid:
                for fee in (10,30):
                    print(grid[0],fee,end=" ")
                    audit(grid,bars,picks,fee)
