"""Build a compact paper-horizon replay from archived adjusted bars."""
import json
from pathlib import Path
from statistics import median
from analysis.rotation_years import calls, early, panel, read, simulate
from finance_ai.strategy_experiment import digest


def summarize(gaps, length):
    if length<=0 or len(gaps)<length:
        raise ValueError("Insufficient complete windows")
    rates = []
    for offset in range(length):
        sample = gaps[offset::length]
        rates.append(100*sum(x>1e-9 for x in sample)/len(sample))
    return dict(windows=len(gaps),median_pp=round(median(gaps),2),
                worst_pp=round(min(gaps),2),best_pp=round(max(gaps),2),
                win_rate=round(100*sum(x>1e-9 for x in gaps)/len(gaps),1),
                low=round(min(rates),1),high=round(max(rates),1))


def replay(days,bars,plan):
    strategy = plan["strategy"]
    picks = dict(calls(days,bars,strategy))
    grid = [d for d in picks if d>="2007"]
    length = plan["evaluation_sessions"]
    gaps = {"SPY":[],"QQQ":[]}
    fee = plan["cost_bps_each_fill"]
    for i in range(len(grid)-length+1):
        window = grid[i:i+length]
        schedule = {d:picks[d] for d in window[::strategy["rebalance_sessions"]]}
        books = simulate(window,bars,schedule,fee)
        qqq = simulate(window,bars,{window[0]:("QQQ",False)},fee)
        for s,control in (("SPY",books["spy"]),("QQQ",qqq["base"])):
            gaps[s].append(100*(books["base"]["net"]-control["net"]))
    return [dict(start=grid[0],end=grid[-1],benchmark=s,**summarize(v,length)) for s,v in gaps.items()]


if __name__=="__main__":
    plan = read("config/paper_trial_v1.json")
    rows = [r for source in (early,panel) for r in replay(*source(plan["strategy"]["symbols"]),plan)]
    data = dict(plan=digest(plan),rows=rows)
    Path("analysis/trial_horizon.json").write_text(json.dumps(data,indent=2)+"\n")
    print(digest(data),data)
