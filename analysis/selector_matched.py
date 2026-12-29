"""Compare research and paper rules on identical historical windows."""
import json
from pathlib import Path
from analysis.selector_horizon import calls, early, outcomes, panel, read, simulate, summarize
from finance_ai.strategy_experiment import digest


def compare(days, bars, plan):
    strategy = plan["strategy"]
    picks = dict(calls(days, bars, strategy))
    index = {day:i for i,day in enumerate(days)}
    length = plan["evaluation_sessions"]
    fee = plan["cost_bps_each_fill"]
    gaps = {"Momentum vs SPY":[], "Selector vs SPY":[], "Selector vs QQQ":[], "Selector vs momentum":[]}
    first = None
    for row in outcomes(days, bars, plan, fee):
        first = first or row["start"]
        start = index[row["start"]]
        window = days[start:start+length]
        if len(window) != length or window[-1] != row["end"]:
            raise ValueError("Mismatched dates")
        schedule = {d:picks[d] for d in window[::strategy["rebalance_sessions"]]}
        books = simulate(window,bars,schedule,fee)
        momentum = 100*books["base"]["net"]
        spy = 100*books["spy"]["net"]
        if abs(row["net"]-row["SPY"]-spy)>1e-8:
            raise ValueError("Mismatched benchmark")
        gaps["Momentum vs SPY"].append(momentum-spy)
        gaps["Selector vs SPY"].append(row["SPY"])
        gaps["Selector vs QQQ"].append(row["QQQ"])
        gaps["Selector vs momentum"].append(row["net"]-momentum)
    if first is None:
        raise ValueError("No matched trials")
    return dict(start=first,end=row["end"],pairs={
        k:dict(**summarize(v,length),ties=round(100*sum(abs(g)<=1e-9 for g in v)/len(v),1))
        for k,v in gaps.items()})


if __name__ == "__main__":
    plan = read("config/paper_trial_v1.json")
    data = dict(plan=digest(plan), histories=[
        compare(*source(plan["strategy"]["symbols"]),plan) for source in (panel,early)])
    Path("analysis/selector_matched.json").write_text(json.dumps(data,indent=2)+"\n")
    print(digest(data))
    for h in data["histories"]:
        print(h["start"],h["end"],[(k,v["win_rate"],v["median_pp"]) for k,v in h["pairs"].items()])
