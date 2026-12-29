"""Opening minute mismatch sensitivity for matched, nonoverlapping DBC starts."""
from statistics import mean, median
from analysis.dbc_trial_minutes import (Path, calls, digest, load, paths, ratios, read,
                                        recent, required)


def shifts(prices,gross,window):
    # Both delay directions must be observable at the same starting minute.
    for m in window:
        if m+1 not in window or any(t not in prices[s] for s in ("SPY","DBC") for t in (m,m+1)):
            continue
        def gap(a,b):
            return 10000*(gross["DBC"]/prices["DBC"][a]-gross["SPY"]/prices["SPY"][b])
        base = gap(m,m)
        yield (base,gap(m,m+1)-base,gap(m+1,m)-base,gap(m+1,m+1)-base)


def replay(horizon):
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    days,bars = recent(strategy)
    picks = dict(calls(days,bars,strategy))
    grid = list(picks)
    rows = list(paths(grid,bars,picks,plan))
    step = strategy["rebalance_sessions"]
    print("sessions",horizon)
    needed = required(grid,rows,step)
    window = range(plan["entry_window_start_minutes_after_open"],plan["entry_window_end_minutes_after_open"])
    cost = plan["cost_bps_each_fill"]
    episodes = []
    for row in rows:
        day = row["entry"]
        end = grid[grid.index(day)+horizon-1]
        key = digest([sorted(needed[day]),list(window)])[:12]
        data = load(Path("research_runs/dbc-trial-minutes")/f"{day}-{key}.json")
        prices = ratios(day,data,window)
        gross = {s:bars[s][end]["c"]/bars[s][day]["o"]*(10000-cost)/(10000+cost)
                 for s in ("DBC","SPY")}
        group = list(shifts(prices,gross,window))
        print(day,len(group),"reversals",[label for i,label in enumerate(("SPY","DBC","both"),1)
                                          if any(r[0]*(r[0]+r[i])<0 for r in group)])
        if group:
            episodes.append(group)
    print("covered",len(episodes),"of",len(rows))
    for i,label in enumerate(("SPY later","DBC later","both later"),1):
        changes = [mean(r[i] for r in group) for group in episodes]
        absolute = [mean(abs(r[i]) for r in group) for group in episodes]
        worst = max(abs(r[i]) for group in episodes for r in group)
        flips = sum(any(r[0]*(r[0]+r[i])<0 for r in group) for group in episodes)
        print(label,"mean signed, median absolute, max absolute bp, sessions flipping",
              round(mean(changes),3),round(median(absolute),3),round(worst,3),flips)


if __name__=="__main__":
    for horizon in (1,21):
        replay(horizon)
