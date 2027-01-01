"""Circular timing controls for the frozen multi-asset paper rule."""
from math import isclose
from statistics import median
from analysis.rotation_years import calls, early, panel, read, simulate


def wealth(days,bars,targets,step,bps):
    if not targets or step<=0 or len(days)!=step*len(targets) or not 0<=bps<10000:
        raise ValueError("Expected complete holding periods and valid costs")
    value,held,fee = 1.0,None,bps/10000
    for i,s in enumerate(targets):
        if s!=held:
            if held:
                value *= 1-fee
            if s:
                value /= 1+fee
            held = s
        if s:
            start = bars[s][days[i*step]]["o"]
            end = bars[s][days[(i+1)*step]]["o"] if i+1<len(targets) else bars[s][days[-1]]["c"]
            value *= end/start
    return value*(1-fee if held else 1)


def compare(days,bars,picks,step,bps):
    days = days[:len(days)//step*step]
    schedule = {d:picks[d] for d in days[::step]}
    labels = [s for s,_ in schedule.values()]
    if len(labels)<2:
        raise ValueError("Need multiple periods")
    scores = [wealth(days,bars,labels[k:]+labels[:k],step,bps) for k in range(len(labels))]
    actual = scores[0]
    books = simulate(days,bars,schedule,bps)
    if not isclose(actual,1+books["base"]["net"],rel_tol=1e-10):
        raise ValueError("Ledger mismatch")
    spy = 1+books["spy"]["net"]
    qqq = wealth(days,bars,["QQQ"]*len(labels),step,bps)
    passive = simulate(days,bars,{days[0]:("QQQ",False)},bps)["base"]
    if not isclose(qqq,1+passive["net"],rel_tol=1e-10):
        raise ValueError("QQQ mismatch")
    return dict(qqq_dd=100*passive["drawdown"],spy_dd=100*books["spy"]["drawdown"],
                rule_dd=100*books["base"]["drawdown"],vs_spy=100*(actual/spy-1),vs_qqq=100*(actual/qqq-1),
                qqq_vs_spy=100*(qqq/spy-1),vs_shift=100*(actual/median(scores[1:])-1),
                shifts_beaten=100*sum(actual>s+1e-10 for s in scores[1:])/(len(scores)-1))


def run():
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    step = strategy["rebalance_sessions"]
    for source in (early,panel):
        days,bars = source(strategy["symbols"])
        picks = dict(calls(days,bars,strategy))
        grid = [d for d in picks if d >= "2007"]
        for cost in (plan["cost_bps_each_fill"],30):
            rows = [compare(grid[i:],bars,picks,step,cost) for i in range(step)]
            print(grid[0],grid[-1],cost)
            for k in rows[0]:
                vals = [r[k] for r in rows]
                print(k,round(median(vals),2),sum(v>(50 if k=="shifts_beaten" else 0) for v in vals))


if __name__=="__main__":
    run()
