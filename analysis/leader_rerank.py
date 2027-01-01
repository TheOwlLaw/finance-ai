"""Rerank momentum without the three widest cross-fund return spreads."""
from math import log, isfinite, fsum
from statistics import median
from analysis.leader_lag import choose_target, early, read, simulate
from analysis.dbc_ridge import panel


def rerank(prices):
    if len(prices)<2 or any(len(p)!=127 or any(not isfinite(x) or x<=0 for x in p)
                            for p in prices.values()):
        raise ValueError("Expected complete positive paired histories")
    changes = {s:[log(b/a) for a,b in zip(p,p[1:])] for s,p in prices.items()}
    spreads = [max(day)-min(day) for day in zip(*changes.values())]
    removed = sorted(range(126),key=lambda i:-spreads[i])[:3]
    scores = {s:fsum(x for i,x in enumerate(series) if i not in removed)
              for s,series in changes.items()}
    best = min(scores,key=lambda s:(-scores[s],s))
    return best if scores[best]>0 else None,removed


def decisions(days,bars,plan):
    if days!=sorted(set(days)) or plan["lookback"]!=126 or plan["rebalance_sessions"]!=21:
        raise ValueError("Unexpected schedule")
    for i in range(127,len(days)+1):
        past = days[i-127:i]
        prices = {s:[bars[s][d]["c"] for d in past] for s in plan["symbols"]}
        alt,removed = rerank(prices)
        yield (days[i] if i<len(days) else None), (choose_target(prices,plan),alt,
                                                 [past[j+1] for j in removed])


def compare(days,bars,picks,cost):
    rows = []
    for offset in range(21):
        grid = days[offset:offset+21*((len(days)-offset)//21)]
        def run(index):
            return simulate(grid,bars,{d:(picks[d][index],False) for d in grid[::21]},cost)
        ref = run(0)
        alt = run(1)["base"]
        rows.append((alt["net"]-ref["base"]["net"],alt["net"]-ref["spy"]["net"],
                     alt["drawdown"]-ref["base"]["drawdown"]))
    return [round(100*median(col),2) for col in zip(*rows)],sum(r[0]>1e-10 for r in rows)


if __name__=="__main__":
    plan = read("config/paper_trial_v1.json")["strategy"]
    for source in (early,panel):
        days,bars = source(plan["symbols"])
        picks = dict(decisions(days,bars,plan))
        print(days[-1],picks.pop(None),flush=True)
        for start,end in (("2006","2017"),("2017","2023"),("2023","2027")):
            grid = [d for d in picks if start<=d<end]
            if grid:
                for fee in (10,30):
                    print(grid[0],grid[-1],fee,compare(grid,bars,picks,fee),flush=True)
