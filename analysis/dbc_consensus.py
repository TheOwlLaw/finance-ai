"""Replay a unanimous SPY override of DBC momentum, without changing orders."""
from statistics import median
from analysis.dbc_ridge import (Baseline, CACHE, Model, STEP, diagnose, disagreements,
                                early, load, panel, read, walk)
from analysis.dbc_volume import balance, calls, simulate, sip


def choices(leader, volume, ridge, average):
    veto = leader=="DBC" and volume<0
    alternative = "SPY" if veto else leader
    return leader,alternative,alternative if ridge<0 and average<0 else leader


def schedules(grid,bars,decisions,cost):
    for offset in range(STEP):
        window = grid[offset:offset+STEP*((len(grid)-offset)//STEP)]
        def run(index):
            plan = {d:(decisions[d][index],False) for d in window[::STEP]}
            return simulate(window,bars,plan,cost)
        result = run(2)
        net = result["base"]["net"]
        yield [100*(net-ref) for ref in (run(0)["base"]["net"],run(1)["base"]["net"],
                                          result["spy"]["net"])]


def main():
    strategy = read("config/paper_trial_v1.json")["strategy"]
    names = strategy["symbols"]
    train = early(names)
    days,bars = panel(names)
    if train[0][-1]>=days[0]:
        raise ValueError("Overlapping history")
    vol = sip(load(CACHE)["raw"],days)
    def predict(model):
        list(walk(model,*train,train=True,asset="DBC"))
        return dict(walk(model,days,bars,asset="DBC"))
    ridge,average = predict(Model()),predict(Baseline())
    decisions = {}
    for date,(leader,_) in calls(days,bars,strategy):
        i = days.index(date)
        weighted = balance(days[i-22:i],bars["DBC"],vol)[1]
        decisions[date] = choices(leader,weighted,ridge[date],average[date])
    changed = {d:float(d in decisions and decisions[d][0]!=decisions[d][2]) for d in ridge}
    rows = list(disagreements(days,bars,dict.fromkeys(ridge,0.),changed))
    print("Overrides",diagnose(rows))
    print("Volume only changes",sum(a!=b for a,b,c in decisions.values()),
          "filtered out",sum(b!=c for a,b,c in decisions.values()))
    removed = [d for d,(a,b,c) in decisions.items() if b!=c]
    print("Removed dates",removed)
    for cost in (10,30):
        results = list(schedules(list(decisions),bars,decisions,cost))
        for name,values in zip(("momentum","volume","SPY"),zip(*results)):
            print(cost,name,round(median(values),3),sum(v>1e-9 for v in values),len(values))


if __name__=="__main__":
    main()
