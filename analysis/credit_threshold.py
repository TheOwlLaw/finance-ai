"""Sensitivity of the registered SPY/DBC rule, without altering its calls."""
from analysis.commodity_switch import decisions, first_signal, older, recent, read, signal, simulate
from pathlib import Path
from analysis.commodity_forward import ROOT, load, refresh

LEVELS = (-100, -50, 0, 50, 100)


def target(pick, equity, credit, threshold):
    return "DBC" if pick == "DBC" and equity <= threshold/10000 and credit >= 0 else "SPY"


def inputs(days, bars, strategy):
    picks = decisions(days,bars,strategy)
    return {days[i+1]:(picks[days[i+1]][0],*signal(days,bars,i)) for i in range(126,len(days)-1)}


def delayed(grid, data):
    # Shift the available signal by one full session, including the initial day.
    return {d:data[grid[i-1]] if i else ("SPY",0,0) for i,d in enumerate(grid)}


def trial(grid, bars, data, level):
    rules = {d:dict(confirmed=target(*data[d],level)) for d in grid}
    schedule = first_signal(grid,rules)
    starts = [d for d,(s,_) in schedule.items() if s=="DBC"]
    gaps = []
    for cost in (10,30):
        result = simulate(grid,bars,schedule,cost)
        gaps.append(round(100*(result["base"]["net"]-result["spy"]["net"]),3))
    return starts,gaps


if __name__ == "__main__":
    current = refresh(read_only_root=Path.cwd())
    row = load(ROOT/(current["through"]+".json"))["following"]
    print(current["through"],[target(row["rotation"],row["equity"],row["credit"],l) for l in LEVELS])
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for source,start in ((older,"2008"),(recent,"2017")):
        days,bars = source(strategy["symbols"])
        data = inputs(days,bars,strategy)
        grid = [d for d in data if d>=start]
        excluded = "2008" if start=="2008" else "2022"
        masked = {d:("SPY",0,0) if d.startswith(excluded) else data[d] for d in grid}
        print("No new starts in",excluded,trial(grid,bars,masked,0))
        print("Delay",trial(grid,bars,delayed(grid,data),0))
        for level in LEVELS:
            starts,gaps = trial(grid,bars,data,level)
            print(grid[0],grid[-1],level,starts,gaps)
