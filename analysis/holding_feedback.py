"""Test whether recent outcomes of each momentum pick support repeating it."""
from collections import defaultdict,deque
from statistics import median
from analysis.leader_lag import calls,early,read,simulate
from analysis.dbc_ridge import panel
from analysis.holding_attribution import split


def feedback(window,bars,picks,step=21):
    history = defaultdict(lambda:deque(maxlen=5))
    result = {}
    for i in range(0,len(window),step):
        day = window[i]
        if i:
            entry = window[i-step]
            prior = picks[entry][0]
            if prior and prior!="SPY":
                def growth(s):
                    return bars[s][window[i-1]]["c"]/bars[s][entry]["o"]
                history[prior].append(growth(prior)>growth("SPY"))
        target = picks[day][0]
        record = history[target]
        if len(record)==5 and sum(record)<3:
            target = "SPY"
        result[day] = target,False
    return result


def evaluate(days,bars,strategy,year,warm=None):
    picks = dict(calls(days,bars,strategy))
    grid = [d for d in picks if d>=year]
    step = strategy["rebalance_sessions"]
    contributions = defaultdict(float)
    results = defaultdict(list)
    for offset in range(step):
        window = grid[offset:offset+step*((len(grid)-offset)//step)]
        base = {d:(picks[d][0],False) for d in window[::step]}
        if warm:
            old,archive,prior = warm
            n = step*(len(old)//step)
            prefix = old[len(old)-n:]
            joined = {s:{**archive[s],**bars[s]} for s in strategy["symbols"]}
            trained = feedback(prefix+window,joined,{**prior,**picks},step)
            alt = {d:trained[d] for d in base}
        else:
            alt = feedback(window,bars,picks,step)
        attribution,cost = split(window,bars,base,10)
        for name,(night,day,_) in attribution.items():
            contributions[name] += 100*(night+day)/step
        contributions["cost"] += 100*cost/step
        for fee in (10,30):
            original = simulate(window,bars,base,fee)
            revised = simulate(window,bars,alt,fee)["base"]
            results[fee].append((revised["net"]-original["base"]["net"],
                                 revised["net"]-original["spy"]["net"],
                                 revised["drawdown"]-original["base"]["drawdown"]))
    print(year,"log contributions",sorted((round(v,2),k) for k,v in contributions.items()))
    for fee,rows in results.items():
        print(fee,[(round(100*median(v),2),sum(x>1e-10 for x in v)) for v in zip(*rows)])


if __name__=="__main__":
    plan = read("config/paper_trial_v1.json")["strategy"]
    old,archive = early(plan["symbols"])
    recent = panel(plan["symbols"])
    evaluate(old,archive,plan,"2007")
    evaluate(*recent,plan,"2017")
    prior = dict(calls(old,archive,plan))
    print("Seeded with completed pre-2017 selections")
    evaluate(*recent,plan,"2017",([d for d in prior if d>="2007"],archive,prior))
