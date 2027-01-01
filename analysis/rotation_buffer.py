"""Keep a positive incumbent when its six-month deficit fits one daily relative standard deviation."""
from math import log, isfinite
from statistics import median, stdev
from analysis.selector_votes import early, panel, read, simulate
from finance_ai.strategy_experiment import choose_target


def pick(history,strategy,held):
    leader = choose_target(history,strategy)
    if held is None or leader is None or leader==held:
        return leader
    incumbent = history[held]
    if incumbent[-1]<=incumbent[0]:
        return leader
    path = [log(a/b) for a,b in zip(history[leader],incumbent)]
    if len(path)!=127 or not all(map(isfinite,path)):
        raise ValueError("Invalid relative history")
    noise = stdev(b-a for a,b in zip(path,path[1:]))
    return held if path[-1]-path[0]<=noise else leader


def schedules(days,bars,strategy,offset):
    if not 0<=offset<21 or days!=sorted(set(days)):
        raise ValueError("Bad phase or calendar")
    base,buffer = {},{}
    held = None
    for i in range(127+offset,len(days),21):
        history = {s:[bars[s][day]["c"] for day in days[i-127:i]] for s in strategy["symbols"]}
        base[days[i]] = (choose_target(history,strategy),False)
        held = pick(history,strategy,held)
        buffer[days[i]] = (held,False)
    return base,buffer


def replay(days,bars,strategy,fees=(0,10,30)):
    for phase in range(21):
        base,buffer = schedules(days,bars,strategy,phase)
        window = days[127+phase:]
        years = len(window)/252
        for fee in fees:
            book = simulate(window,bars,base,fee)
            other = simulate(window,bars,buffer,fee)["base"]
            def annual(r):
                return 100*((1+r["net"])**(1/years)-1)
            a,b,s = map(annual,(book["base"],other,book["spy"]))
            yield dict(phase=phase,fee=fee,base=a,buffer=b,spy=s,change=b-a,excess=b-s,
                       fills=book["base"]["trades"],newfills=other["trades"],
                       draw=100*book["base"]["drawdown"],newdraw=100*other["drawdown"])


def trials(days,bars,strategy):
    for i in range(len(days)-63,126,-63):
        batch = days[i-127:i+63]
        a,b = schedules(batch,bars,strategy,0)
        books = simulate(batch[127:],bars,a,10)
        alt = simulate(batch[127:],bars,b,10)["base"]
        yield dict(date=days[i],changed=a!=b,change=100*(alt["net"]-books["base"]["net"]),
                   excess=100*(alt["net"]-books["spy"]["net"]))


if __name__=="__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for source in (early,panel):
        days,bars = source(strategy["symbols"])
        days = [d for d in days if d>="2007"]
        rows = list(replay(days,bars,strategy))
        print(days[0],days[-1])
        for fee in (0,10,30):
            group = [r for r in rows if r["fee"]==fee]
            print(fee,{k:round(median(r[k] for r in group),4) for k in group[0] if k not in ("phase","fee")},
                  "better",sum(r["change"]>0 for r in group),"beat spy",sum(r["excess"]>0 for r in group))
        blocks = list(trials(days,bars,strategy))
        changed = [r["change"] for r in blocks if r["changed"]]
        print("63 sessions",len(blocks),"changed",len(changed),"improved",sum(v>0 for v in changed),
              "mean change all",sum(changed)/len(blocks),"beat SPY",sum(r["excess"]>0 for r in blocks))
