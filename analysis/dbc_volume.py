"""Does weighting price direction by volume improve DBC selection?"""
from datetime import datetime
from math import isfinite
from pathlib import Path
from statistics import median

from analysis.early_cycles import ROOT
from analysis.leader_lag import early, recent, read, calls, simulate
from analysis.momentum_neighbors import CACHE, load, normalize_bars
from finance_ai.strategy_experiment import NY
from finance_ai.timeutils import parse_timestamp


def volumes(rows, days):
    result = {}
    for stamp, value in rows:
        day = stamp.astimezone(NY).date().isoformat()
        if day < days[0]:
            continue
        if day in result or not isfinite(value) or value < 0:
            raise ValueError("Invalid volume")
        result[day] = value
    if sorted(result) != days:
        raise ValueError("Volume calendar mismatch")
    return result


def balance(prior, prices, volume):
    if len(prior) != 22 or prior != sorted(set(prior)):
        raise ValueError("Expected 22 prior closes")
    equal = weighted = total = 0
    for a,b in zip(prior,prior[1:]):
        x,y = prices[a]["c"],prices[b]["c"]
        sign = int(y>x)-int(y<x)
        equal += sign
        weighted += volume[b]*sign
        total += volume[b]
    if not total:
        raise ValueError("No volume")
    return equal, weighted/total


def compare(days,bars,vol,strategy,cost):
    schedule = {}
    for i,(day,(leader,_)) in enumerate(calls(days,bars,strategy),strategy["lookback"]+1):
        if day < "2007":
            continue
        equal, weighted = balance(days[i-22:i],bars["DBC"],vol)
        def choose(value):
            return "SPY" if leader=="DBC" and value<0 else leader
        schedule[day] = leader, choose(equal), choose(weighted)
    grid = list(schedule)
    records = []
    for offset in range(21):
        window = grid[offset:offset+21*((len(grid)-offset)//21)]
        dates = window[::21]
        results = []
        for k in range(3):
            test = simulate(window,bars,{d:(schedule[d][k],False) for d in dates},cost)
            results.append(test["base"]["net"])
        records.append([100*(results[2]-v) for v in [*results[:2],test["spy"]["net"]]])
    for name,col in zip(("rotation","equal","spy"),zip(*records)):
        print(cost,name,round(median(col),3),sum(v>1e-9 for v in col),sum(v< -1e-9 for v in col))


def sip(raw, days):
    return volumes(((parse_timestamp(r["t"]),r["v"]) for r in raw["DBC"]), days)


def panels(strategy):
    for old in (True,False):
        days,bars = early(strategy["symbols"]) if old else recent(strategy)
        if old:
            data = load(ROOT/"DBC.json")
            vol = volumes(((datetime.fromtimestamp(t,NY),v) for t,v in zip(
                data["timestamp"],data["indicators"]["quote"][0]["volume"],strict=True)),days)
        else:
            vol = sip(load(CACHE)["raw"],days)
        yield days, bars, vol


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for days,bars,vol in panels(strategy):
        print(days[0],days[-1])
        for cost in (10,30):
            compare(days,bars,vol,strategy,cost)
    raw = load(Path("research_runs/cross-market-shadow-v1/2026-12-28.json"))["bars"]
    days,bars = normalize_bars(raw,strategy["symbols"],"SPY")
    print(days[-1],balance(days[-22:],bars["DBC"],sip(raw,days)))
