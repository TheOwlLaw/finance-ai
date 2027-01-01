"""Conditional timing diagnostic for the 63-session feedback rule."""
from itertools import permutations
from statistics import mean,median
from analysis.trial_feedback import calls, early, panel, read, simulate, gate


def alternatives(original,chosen):
    # Only change which occurrences of a repeated pick are replaced.
    if len(original)!=3 or len(chosen)!=3:
        raise ValueError("Expected three decisions")
    for order in sorted(set(permutations(chosen)),key=repr):
        if order!=chosen and all(y==x or (x and y=="SPY") for x,y in zip(original,order)):
            yield order


def contrast(window,bars,original,chosen,cost):
    def run(order):
        schedule = {day:(s,False) for day,s in zip(window[::21],order)}
        return simulate(window,bars,schedule,cost)["base"]
    controls = [run(p) for p in alternatives(original,chosen)]
    if not controls:
        return None,None
    actual = run(chosen)
    def gap(group):
        return 100*(actual["net"]-mean(r["net"] for r in group)) if group else None
    return gap(controls),gap([r for r in controls if r["trades"]==actual["trades"]])


def evaluate(days,bars,strategy,cost):
    picks = dict(calls(days,bars,strategy))
    grid = list(picks)
    signals = {d:gate(grid,bars,picks,i,cost) for i,d in enumerate(grid) if i>=63 and d>="2007"}
    dates = list(signals)
    lagged = []
    rows = []
    for i in range(len(dates)-62):
        window = dates[i:i+63]
        original = tuple(picks[d][0] for d in window[::21])
        chosen = tuple("SPY" if s and signals[d]<=0 else s for d,s in zip(window[::21],original))
        if i>=21:
            delayed = {d:("SPY" if s and signals[dates[i+j*21-21]]<=0 else s,False)
                       for j,(d,s) in enumerate(zip(window[::21],original))}
            current = {d:(s,False) for d,s in zip(window[::21],chosen)}
            later = simulate(window,bars,delayed,cost)
            now = simulate(window,bars,current,cost)
            lagged.append((100*(later["base"]["net"]-now["base"]["net"]),
                           100*(later["base"]["net"]-later["spy"]["net"])))
        rows.append(contrast(window,bars,original,chosen,cost))
    print(dates[0],days[-1],cost,len(rows))
    for label,sample in zip(("delayed vs current","delayed vs SPY"),zip(*lagged)):
        averages = [mean(sample[k::63]) for k in range(63)]
        print(label,round(median(averages),4),sum(a>0 for a in averages))
    for name,values in zip(("exposure","exposure and trades"),zip(*rows)):
        groups = [[v for v in values[k::63] if v is not None] for k in range(63)]
        usable = [g for g in groups if g]
        print(name,"matched",sum(map(len,usable)),"median n",median(map(len,groups)),
              "median mean pp",round(median(map(mean,usable)),4),
              "positive",sum(mean(g)>0 for g in usable),"of",len(usable),
              "without best",sum(mean(sorted(g)[:-1])>0 for g in usable if len(g)>1),
              "of",sum(len(g)>1 for g in usable))


if __name__=="__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for source in (early,panel):
        days,bars = source(strategy["symbols"])
        for cost in (10,30):
            evaluate(days,bars,strategy,cost)
