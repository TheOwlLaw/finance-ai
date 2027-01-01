"""Allocate by the previous 21 rule choices, with costs on actual turnover."""
from collections import Counter
from math import log, expm1, isfinite
from statistics import median
from analysis.expiry_veto import simulate as reference
from analysis.selector_votes import calls, early, panel, read, votes, plurality


def weights(ballot,momentum):
    if len(ballot)!=21:
        raise ValueError("Incomplete ballot")
    winner = plurality(ballot)
    def holding(rule):
        return momentum if rule=="Momentum" else rule
    counts = Counter(map(holding,ballot))
    best = holding(winner)
    return {k:v/21 for k,v in counts.items() if k},({best:1.} if best else {})


def rebalance(total,positions,target,cost):
    if not 0<=cost<1 or any(not isfinite(v) or v<0 for v in target.values()) or sum(target.values())>1+1e-12:
        raise ValueError("Invalid allocation")
    symbols = positions.keys() | target.keys()
    value = total
    for _ in range(32):
        expense = cost*sum(abs(target.get(s,0)*value-positions.get(s,0)) for s in symbols)
        if abs(value+expense-total)<1e-13*total:
            return value
        value = total-expense
    raise ValueError("Unbalanced trades")


def simulate(days,bars,schedule,fee):
    cash,units,peak,dd = 1.,{},1.,0.
    cost = fee/10000
    years = {}
    for d in days:
        if d in schedule:
            target = schedule[d]
            positions = {s:u*bars[s][d]["o"] for s,u in units.items()}
            value = rebalance(cash+sum(positions.values()),positions,target,cost)
            units = {s:value*w/bars[s][d]["o"] for s,w in target.items()}
            cash = max(0,1-sum(target.values()))*value
        closing = sum(u*bars[s][d]["c"] for s,u in units.items())
        equity = cash+closing*(1-cost if d==days[-1] else 1)
        peak = max(peak,equity)
        dd = min(dd,equity/peak-1)
        years[d[:4]] = equity
    return years,dd


def relative(a,b):
    if a.keys()!=b.keys() or len(a)<2:
        raise ValueError("Incomplete annual comparison")
    previous = 0
    gains = []
    for year in sorted(a):
        current = log(a[year]/b[year])
        gains.append(current-previous)
        previous = current
    return 100*expm1(previous),100*expm1(previous-max(gains))


def replay(days,bars,strategy):
    picks = dict(calls(days,bars,strategy))
    grid = [d for d in picks if d>="2007"]
    daily = dict(votes(grid,bars,picks,21,10))
    for offset in range(21):
        start = 252+20+offset
        span = grid[start:start+21*((len(grid)-start)//21)]
        blend,top = {},{}
        for i in range(start,start+len(span),21):
            d = grid[i]
            blend[d],top[d] = weights([daily[j] for j in range(i-20,i+1)],picks[d][0])
        for fee in (10,30):
            active,dd = simulate(span,bars,blend,fee)
            winner,base_dd = simulate(span,bars,top,fee)
            control = reference(span,bars,{d:(next(iter(w),None),False) for d,w in top.items()},fee)
            if abs(winner[span[-1][:4]]-1-control["base"]["net"])>1e-9:
                raise ValueError("Winner does not reconcile")
            spy,_ = simulate(span,bars,{span[0]:{"SPY":1}},fee)
            qqq,_ = simulate(span,bars,{span[0]:{"QQQ":1}},fee)
            if abs(spy[span[-1][:4]]-1-control["spy"]["net"])>1e-9:
                raise ValueError("SPY does not reconcile")
            yield fee,(*relative(active,spy),*relative(active,qqq),*relative(active,winner),100*(dd-base_dd))


if __name__=="__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for source in (early,panel):
        days,bars = source(strategy["symbols"])
        rows = list(replay(days,bars,strategy))
        for fee in (10,30):
            print(days[0],days[-1],fee,[(round(median(x),3),sum(v>1e-8 for v in x))
                  for x in zip(*(r for f,r in rows if f==fee))],flush=True)
