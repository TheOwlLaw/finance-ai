"""Disable the SPY substitution separately for each winning fund, keeping ranks fixed."""
from statistics import mean,median
from analysis.leader_sessions import decisions,signals,simulate,early,panel,read


def schedules(window,picks):
    base = {d:(picks[d][0],False) for d in window[::21]}
    full = {d:("SPY",False) if picks[d][1] else v for d,v in base.items()}
    ablated = {s:{d:base[d] if base[d][0]==s else full[d] for d in base}
               for s in {base[d][0] for d in base if full[d]!=base[d]}}
    return base,full,ablated


def evaluate(grid,bars,picks,symbols,fee):
    effects = {s:[] for s in ["all",*symbols]}
    affected = {s:0 for s in effects}
    for offset in range(63):
        sample = {s:[] for s in effects}
        for i in range(offset,len(grid)-62,63):
            window = grid[i:i+63]
            base,full,variants = schedules(window,picks)
            old = simulate(window,bars,base,fee)
            value = simulate(window,bars,full,fee)["base"]["net"]
            for s in effects:
                alternative = value
                if s in variants:
                    alternative = simulate(window,bars,variants[s],fee)["base"]["net"]
                affected[s] += int(s in variants or (s=="all" and bool(variants)))
                sample[s].append((alternative-old["base"]["net"],alternative-old["spy"]["net"],value-alternative))
        for s in effects:
            effects[s].append(tuple(100*mean(col) for col in zip(*sample[s])))
    return {s:(affected[s],*[round(median(col),3) for col in zip(*rows)],
               sum(r[0]>1e-10 for r in rows),sum(r[1]>1e-10 for r in rows)) for s,rows in effects.items()}


def isolated(grid,bars,picks,symbol,fee):
    gains = []
    free = 0
    for i,day in enumerate(grid):
        if i<free or i+63>len(grid) or picks[day]!=(symbol,True):
            continue
        window = grid[i:i+63]
        _,full,variants = schedules(window,picks)
        def net(schedule):
            return simulate(window,bars,schedule,fee)["base"]["net"]
        gains.append(100*(net(full)-net(variants[symbol])))
        free = i+63
    return len(gains),sum(g>0 for g in gains),round(mean(gains),3) if gains else None


if __name__=="__main__":
    plan = read("config/paper_trial_v1.json")["strategy"]
    symbols = sorted(set(plan["symbols"])-{"SPY"})
    for source in (early,panel):
        days,bars = source(plan["symbols"])
        picks = decisions(dict(signals(days,bars,plan)))
        grid = [d for d in picks if d]
        for fee in (10,30):
            print("isolated",fee,{s:isolated(grid,bars,picks,s,fee) for s in symbols},flush=True)
            print(grid[0],grid[-1],fee,evaluate(grid,bars,picks,symbols,fee),flush=True)
