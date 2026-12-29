"""Does the original leader beat SPY during both parts of the trading day?"""
from math import isclose
from statistics import mean,median
from analysis.expiry_veto import simulate
from analysis.leader_lag import compare, episodes, early, read
from analysis.leader_feed import panel, ranks
from finance_ai.session_components import components


def split(data,dates,symbol):
    def growth(key):
        return data[key][dates[-1]]["c"]/data[key][dates[0]]["c"]
    relative = [growth(part+symbol)/growth(part+"SPY") for part in ("overnight/","regular/")]
    if not isclose(relative[0]*relative[1],growth(symbol)/growth("SPY"),rel_tol=1e-9):
        raise ValueError("Session attribution mismatch")
    return tuple(100*(factor-1) for factor in relative)


def signals(days,bars,plan):
    data = components(days,bars)
    for i in range(126,len(days)):
        dates = days[i-126:i+1]
        pick,_,_ = ranks(dates,bars,plan)
        legs = split(data,dates,pick) if pick not in (None,"SPY") else None
        yield days[i+1] if i+1<len(days) else None,(pick,legs)


def decisions(rows):
    return {day:(s,legs is not None and min(legs)<=0) for day,(s,legs) in rows.items()}


def trials(grid,bars,picks,fee):
    offsets = []
    for offset in range(63):
        gaps = []
        for i in range(offset,len(grid)-62,63):
            window = grid[i:i+63]
            base = {d:(picks[d][0],False) for d in window[::21]}
            alt = {d:("SPY",False) if picks[d][1] else base[d] for d in base}
            old = simulate(window,bars,base,fee)
            value = simulate(window,bars,alt,fee)["base"]["net"]
            gaps.append((value-old["base"]["net"],value-old["spy"]["net"]))
        offsets.append(tuple(mean(values) for values in zip(*gaps)))
    return [(round(100*median(col),3),sum(x>1e-10 for x in col)) for col in zip(*offsets)]


def study(days,bars,plan):
    rows = dict(signals(days,bars,plan))
    print(days[-1],rows.pop(None))
    picks = decisions(rows)
    for start,end in (("2006","2017"),("2017","2023"),("2023","2027"),("2017","2027")):
        grid = [d for d in picks if start<=d<end]
        if not grid:
            continue
        print(grid[0],grid[-1])
        for fee in (10,30):
            print(fee,compare(grid,bars,picks,21,fee,False),trials(grid,bars,picks,fee))
        for group in ("overnight","regular","both"):
            def matches(legs):
                if legs is None:
                    return False
                return ("regular" if legs[0]<=0 else "overnight" if legs[1]<=0 else "both")==group
            dbc = {d:(s,s=="DBC" and matches(legs)) for d,(s,legs) in rows.items()}
            print(group,episodes(grid,bars,dbc,21,10))


if __name__=="__main__":
    plan = read("config/paper_trial_v1.json")["strategy"]
    for source in (early,panel):
        study(*source(plan["symbols"]),plan)
