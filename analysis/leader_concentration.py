"""Stress-test leadership by removing three paired return days from the signal only."""
from math import expm1, fsum, isfinite, log

from analysis.dbc_ridge import panel
from analysis.leader_lag import choose_target, compare, early, episodes, read


def concentration(asset, spy):
    if len(asset)!=127 or len(spy)!=127 or not all(isfinite(p) and p>0 for p in (*asset,*spy)):
        raise ValueError("Expected 127 valid paired closes")
    relative = [log(a/b) for a,b in zip(asset,spy)]
    daily = sorted(b-a for a,b in zip(relative,relative[1:]))
    return tuple(expm1(fsum(sample)) for sample in (daily,daily[:-3],daily[3:-3]))


def calls(days,bars,plan):
    if plan["lookback"]!=126 or sorted(set(days))!=days:
        raise ValueError("Unexpected history")
    for i in range(127,len(days)+1):
        prices = {s:[bars[s][d]["c"] for d in days[i-127:i]] for s in plan["symbols"]}
        pick = choose_target(prices,plan)
        values = concentration(prices[pick],prices["SPY"]) if pick and pick!="SPY" else (0.,)*3
        yield days[i] if i<len(days) else None, (pick,values)


def study(days,bars,plan):
    records = dict(calls(days,bars,plan))
    print(days[-1],records.pop(None))
    for start,end in (("2006","2017"),("2017","2023"),("2023","2027")):
        grid = [d for d in records if start<=d<end]
        if not grid:
            continue
        for index in (1,2):
            picks = {d:(s,raw>0 and values[index-1]<=0)
                     for d,(s,(raw,*values)) in records.items()}
            print(grid[0],index,episodes(grid,bars,picks,21,10))
            dbc = {d:(s,flag and s=="DBC") for d,(s,flag) in picks.items()}
            print("DBC only",episodes(grid,bars,dbc,21,10))
            for fee in (10,30):
                print(fee,compare(grid,bars,picks,21,fee,False))


if __name__=="__main__":
    plan = read("config/paper_trial_v1.json")["strategy"]
    for source in (early,panel):
        study(*source(plan["symbols"]),plan)
