"""Check concentration by entry year and freeze a fund choice before each year."""
from math import log
from statistics import mean
from analysis.leader_sessions import panel, read, signals, decisions
from analysis.rotation_timing import ratio, annual


def blocks(grid,bars,picks,offset):
    if len(grid)-offset<21:
        return [],[]
    sample = grid[offset:offset+21*((len(grid)-offset)//21)]
    rows = []
    for i,date in enumerate(sample[::21]):
        s,veto = picks[date]
        if s in (None,"SPY"):
            continue
        gain = 100*log(ratio(i,"SPY",sample,bars,21)/ratio(i,s,sample,bars,21))
        rows.append((date[:4],s,veto,gain))
    return sample,rows


def timing(rows,symbol,omit=None):
    group = [(v,g) for year,s,v,g in rows if s==symbol and year!=omit]
    if not group or len(set(v for v,g in group))<2:
        return 0.
    avg = mean(g for v,g in group)
    return sum(g-avg for v,g in group if v)


def choose(grid,bars,picks,year,symbols):
    history = [date for date in grid if date<year]
    runs = [blocks(history,bars,picks,i)[1] for i in range(21)]
    scores = {s:mean(timing(rows,s) for rows in runs) for s in sorted(symbols) if s!="SPY"}
    top = max(scores,key=scores.get)
    return top if scores[top]>1e-9 else None


def run():
    plan = read("config/paper_trial_v1.json")["strategy"]
    days,bars = panel(plan["symbols"])
    picks = decisions(dict(signals(days,bars,plan)))
    grid = [d for d in picks if d and d<="2026-12-28"]
    recent = [d for d in grid if d>="2023"]
    years = sorted(set(d[:4] for d in recent))
    frozen = {y:choose(grid,bars,picks,y,plan["symbols"]) for y in years}
    print(frozen)
    runs = [blocks(recent,bars,picks,i) for i in range(21)]
    for y in [None]+years:
        values = [timing(rows,"GLD",y) for _,rows in runs]
        print(y,round(mean(values),3),sum(x>1e-9 for x in values))
    for fee in (10,30):
        gaps = []
        for sample,_ in runs:
            dates = sample[::21]
            base = [picks[d][0] for d in dates]
            model = ["SPY" if picks[d][1] and s==frozen[d[:4]] else s for d,s in zip(dates,base)]
            result = annual(model,sample,bars,21,fee)
            gaps.append([result-annual(b,sample,bars,21,fee) for b in (base,["SPY"]*len(base))])
        print(fee,[(round(mean(col),3),sum(v>1e-9 for v in col)) for col in zip(*gaps)])


if __name__=="__main__":
    run()
