"""Stress-test repeated fresh 63-session momentum trials across start dates."""
from statistics import mean, median
from analysis.leader_lag import calls, early, read, simulate
from analysis.dbc_ridge import panel


def cohorts(days,bars,strategy,cost=10):
    picks = dict(calls(days,bars,strategy))
    grid = [d for d in picks if d >= "2007"]
    results = []
    for i in range(len(grid)-62):
        window = grid[i:i+63]
        schedule = {d:(picks[d][0],False) for d in window[::21]}
        trial = simulate(window,bars,schedule,cost)
        results.append((window[0],schedule[window[0]][0],
                        100*(trial["base"]["net"]-trial["spy"]["net"])))
    return results


def stress(values):
    if len(values)<3:
        raise ValueError("Need at least three trials")
    ordered = sorted(values)
    return (len(values),mean(v>0 for v in values),mean(values),median(values),
            mean(ordered[:-1]),mean(ordered[1:]))


def spaced(rows,offset):
    available = offset
    for i,(_,pick,gap) in enumerate(rows):
        if i>=available and pick=="DBC":
            yield gap
            available = i+63


def summarize(rows):
    if len(rows)<3*63 or [r[0] for r in rows]!=sorted({r[0] for r in rows}):
        raise ValueError("Short or unordered history")
    schedules = [stress([r[2] for r in rows[k::63]]) for k in range(63)]
    for name,col in zip(("holds","win rate","mean","median","remove best","remove worst"),zip(*schedules)):
        print(name,*(round(x,4) for x in (min(col),median(col),max(col))),
              "positive",sum(x>0 for x in col))
    first = next(i for i,r in enumerate(rows) if r[1]=="DBC")
    selected = [stress(list(spaced(rows,first+k))) for k in range(63)]
    print("DBC first eligible",selected[0])
    print("DBC offset ranges",[(round(min(c),3),round(max(c),3)) for c in zip(*selected)])
    for pick in ("DBC",None):
        subset = [r[2] for r in rows if r[1]==pick]
        if len(subset)>=3:
            print("overlapping starts",pick,stress(subset))


if __name__=="__main__":
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    if strategy["rebalance_sessions"]!=21 or plan["evaluation_sessions"]!=63:
        raise ValueError("Unexpected trial length")
    for source in (early,panel):
        days,bars = source(strategy["symbols"])
        rows = cohorts(days,bars,strategy,plan["cost_bps_each_fill"])
        print(rows[0][0],rows[-1][0],days[-1])
        summarize(rows)
