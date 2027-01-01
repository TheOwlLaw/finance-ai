"""Compare latest selector with plurality of the last 21 daily selections."""
from collections import Counter
from statistics import median
from analysis.rule_selection import BLOCKS, RULES, calls, early, panel, read, schedules, simulate
from analysis.rotation_placebo import wealth
from analysis.rotation_years import contributions
from math import expm1


def votes(grid,bars,picks,step,fee):
    n = BLOCKS*step
    for end in range(n,len(grid)+1):
        past = grid[end-n:end]
        scores = {name:wealth(past,bars,[s for s,_ in orders.values()],step,fee)
                  for name,orders in schedules(past,picks,step).items()}
        yield end,max(scores,key=scores.get)


def plurality(choices):
    counts = Counter(choices)
    if not choices or set(counts)-set(RULES):
        raise ValueError("Invalid selector votes")
    # Resolve ties in favor of the most recent vote among the leaders.
    return max(reversed(choices),key=counts.get)


def replay(grid,bars,picks,step,fee):
    daily = dict(votes(grid,bars,picks,step,fee))
    first = BLOCKS*step+step-1
    results = []
    for start in range(first,first+step):
        days = grid[start:start+((len(grid)-start)//step)*step]
        rules = schedules(days,picks,step)
        original,smoothed = {},{}
        for i in range(start,start+len(days),step):
            d = grid[i]
            original[d] = rules[daily[i]][d]
            vote = plurality([daily[j] for j in range(i-step+1,i+1)])
            smoothed[d] = rules[vote][d]
        def terminal(orders):
            return 1+simulate(days,bars,orders,fee)["base"]["net"]
        value = terminal(smoothed)
        row = [100*(value/terminal(control)-1) for control in (original,rules["SPY"],rules["QQQ"])]
        active = contributions(days,bars,smoothed,fee)
        passive = contributions(days,bars,rules["QQQ"],fee)
        for gaps in (list(active.values()),[active[y]-passive[y] for y in active]):
            row.append(100*expm1(sum(gaps)-max(gaps)))
        results.append(row)
    return results,list(daily.values())[-step:]


if __name__=="__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for source in (early,panel):
        days,bars = source(strategy["symbols"])
        picks = dict(calls(days,bars,strategy))
        grid = [d for d in picks if d>="2007"]
        for fee in (10,30):
            rows,last = replay(grid,bars,picks,strategy["rebalance_sessions"],fee)
            print(grid[-1],fee,Counter(last),plurality(last),last[-1])
            for label,col in zip(("latest","SPY","QQQ","ex-best SPY","ex-best QQQ"),zip(*rows)):
                print(label,round(median(col),2),sum(v>1e-8 for v in col))
