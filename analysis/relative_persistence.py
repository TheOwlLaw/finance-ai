"""Does relative momentum survive removing the five best relative days?"""
from math import log, expm1
from statistics import mean, median
from analysis.selector_votes import early, panel, read
from finance_ai.strategy_experiment import choose_target


def strength(stock,spy):
    if len(stock)!=127 or len(spy)!=127:
        raise ValueError("Expected 126 moves")
    relative = [log(a/b) for a,b in zip(stock,spy)]
    changes = sorted(b-a for a,b in zip(relative,relative[1:]))
    return tuple(100*expm1(v) for v in (sum(changes),sum(changes[:-5])))


def select(days,bars,strategy):
    history = {s:[bars[s][day]["c"] for day in days] for s in strategy["symbols"]}
    pick = choose_target(history,strategy)
    return pick, strength(history[pick],history["SPY"]) if pick else (0,0)


def replay(days,bars,strategy):
    records = []
    for i in range(127,len(days)-20):
        pick,(lead,residual) = select(days[i-127:i],bars,strategy)
        def growth(s):
            return bars[s][days[i+20]]["c"]/bars[s][days[i]]["o"]*.999/1.001 if s else 1
        gap = 100*(growth(pick)-growth("SPY"))
        records.append((days[i],pick,residual,gap))
    return records


def stats(records):
    for phase in range(21):
        block = records[phase::21]
        original = [gap for day,s,x,gap in block]
        filtered = [0 if s and x<=0 else gap for day,s,x,gap in block]
        yield mean(original),mean(filtered),mean(filtered)-mean(original),sum(s not in ("SPY",None) and x<=0 for day,s,x,gap in block)


if __name__=="__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for source in (panel,early):
        days,bars = source(strategy["symbols"])
        days = [d for d in days if d>="2007"]
        print(days[0],days[-1],select(days[-127:],bars,strategy))
        records = replay(days,bars,strategy)
        for col in zip(*stats(records)):
            print(min(col),median(col),max(col),sum(x>0 for x in col))
        for tag in (True,False):
            gaps = [g for d,s,x,g in records if s=="DBC" and (x>0)==tag]
            print("DBC",tag,len(gaps),mean(gaps) if gaps else None)
