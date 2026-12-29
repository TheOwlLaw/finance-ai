"""Use the last completed 63-session shadow trial to gate the next rotation."""
from statistics import median
from analysis.trial_cohorts import calls, early, panel, read, simulate, stress


def gate(grid,bars,picks,i,cost):
    if i<63 or i>len(grid):
        raise ValueError("Need 63 completed sessions")
    history = grid[i-63:i]
    original = {d:(picks[d][0],False) for d in history[::21]}
    result = simulate(history,bars,original,cost)
    return result["base"]["net"]-result["spy"]["net"]


def evaluate(days,bars,strategy,cost):
    picks = dict(calls(days,bars,strategy))
    grid = list(picks)
    signals = {d:gate(grid,bars,picks,i,cost) for i,d in enumerate(grid) if i>=63 and d>="2007"}
    eligible = [d for d in signals if picks[d][0] not in (None,"SPY")]
    print("substituted",sum(signals[d]<=0 for d in eligible),"of",len(eligible))
    rows = []
    dates = list(signals)
    for i in range(len(dates)-62):
        window = dates[i:i+63]
        base = {d:(picks[d][0],False) for d in window[::21]}
        alt = {d:("SPY",False) if target and signals[d]<=0 else (target,False)
               for d,(target,_) in base.items()}
        inverse = {d:("SPY",False) if target and signals[d]>0 else (target,False)
                   for d,(target,_) in base.items()}
        opposite = simulate(window,bars,inverse,cost)["base"]
        ref = simulate(window,bars,base,cost)
        chosen = simulate(window,bars,alt,cost)["base"]
        rows.append((100*(chosen["net"]-opposite["net"]),100*(chosen["net"]-ref["spy"]["net"]),
                     100*(chosen["net"]-ref["base"]["net"]),
                     100*(chosen["drawdown"]-ref["base"]["drawdown"])))
    print(dates[0],days[-1],cost,"next gate pp",round(100*gate(grid,bars,picks,len(grid),cost),4))
    for label,values in zip(("vs inverse","vs SPY","vs original","drawdown change"),zip(*rows)):
        schedules = [stress(values[k::63]) for k in range(63)]
        print(label,"median mean, positive schedules, positive without best",
              round(median(r[2] for r in schedules),4),
              sum(r[2]>1e-10 for r in schedules),sum(r[4]>1e-10 for r in schedules))


if __name__=="__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for source in (early,panel):
        days,bars = source(strategy["symbols"])
        for cost in (10,30):
            evaluate(days,bars,strategy,cost)
