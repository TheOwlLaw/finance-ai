"""Separate timing from changing the number of blocks held in each leader."""
from collections import defaultdict
from math import log, isclose
from statistics import mean
from analysis.leader_sessions import early, panel, read, signals, decisions
from analysis.rotation_timing import ratio, annual


def decompose(sample, bars, picks):
    if not sample or len(sample)%21:
        raise ValueError("Expected complete 21-session blocks")
    rows = [picks[d] for d in sample[::21]]
    base = [s for s,_ in rows]
    rule = ["SPY" if veto else s for s,veto in rows]
    groups = defaultdict(list)
    scale = 25200/len(sample)
    for i,(symbol,veto) in enumerate(rows):
        if symbol in (None,"SPY"):
            if veto:
                raise ValueError("Invalid substitution")
            continue
        gain = scale*log(ratio(i,"SPY",sample,bars,21)/ratio(i,symbol,sample,bars,21))
        groups[symbol].append((gain,veto))
    parts = {}
    for symbol,group in groups.items():
        n = sum(v for _,v in group)
        exposure = n*mean(g for g,_ in group)
        timing = sum(g for g,v in group if v)-exposure
        parts[symbol] = (exposure,timing,0<n<len(group))
    def gap(cost):
        def growth(book):
            return log(1+annual(book,sample,bars,21,cost)/100)
        return 100*(growth(rule)-growth(base))
    gross,net = gap(0),gap(10)
    if not isclose(sum(a+b for a,b,_ in parts.values()),gross,abs_tol=1e-9):
        raise ValueError("Attribution mismatch")
    return parts,net-gross,net


def summarize(grid,bars,picks):
    results = [decompose(grid[i:i+21*((len(grid)-i)//21)],bars,picks) for i in range(21)]
    funds = sorted(set().union(*(row for row,_,_ in results)))
    for s in funds:
        values = [row.get(s,(0,0,False)) for row,_,_ in results]
        if any(a or b for a,b,_ in values):
            print(s,round(mean(a for a,_,_ in values),3),round(mean(b for _,b,_ in values),3),
                  sum(m for _,_,m in values),sum(b>1e-9 for _,b,_ in values))
    print("cost effect, net",round(mean(c for _,c,_ in results),3),round(mean(n for _,_,n in results),3))


if __name__=="__main__":
    plan = read("config/paper_trial_v1.json")["strategy"]
    for source in (early,panel):
        days,bars = source(plan["symbols"])
        picks = decisions(dict(signals(days,bars,plan)))
        for start,end in (("2006","2017"),("2017","2023"),("2023","2027"),("2017","2027")):
            grid = [d for d in picks if d and start<=d<end]
            if grid:
                print(grid[0],grid[-1])
                summarize(grid,bars,picks)
