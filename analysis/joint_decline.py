"""Test whether joint equity and Treasury weakness improves commodity rotation."""
from statistics import mean, median
from analysis.relative_leader import early, recent, read, replay
from finance_ai.strategy_experiment import choose_target


def decide(history, strategy):
    span = strategy["rebalance_sessions"]
    if not 0 < span <= strategy["lookback"] or any(
            len(history[s]) <= strategy["lookback"] for s in strategy["symbols"]):
        raise ValueError("Incomplete prior closes")
    leader = choose_target(history, strategy)
    rotation = leader if leader in ("GLD", "DBC") else "SPY"
    joint = all(history[s][-1] < history[s][-1-span] for s in ("SPY","IEF"))
    return rotation, rotation if joint else "SPY"


def signals(days, bars, strategy):
    width = strategy["lookback"] + 1
    for i in range(width,len(days)):
        history = {s:[bars[s][d]["c"] for d in days[i-width:i]] for s in strategy["symbols"]}
        yield days[i], decide(history, strategy)


def episodes(grid, bars, picks, step, cost):
    groups = {"joint":[], "other":[]}
    available = 0
    for i,day in enumerate(grid):
        leader, filtered = picks[day]
        if leader == "SPY" or i < available or i+step > len(grid):
            continue
        end = grid[i+step-1]
        def gross(s):
            return bars[s][end]["c"]/bars[s][day]["o"]
        gap = 100*(gross(leader)-gross("SPY"))*(10000-cost)/(10000+cost)
        groups["joint" if filtered != "SPY" else "other"].append((day,leader,gap))
        available = i+step
    return groups


def evaluate(grid, bars, picks, step, cost):
    rows = list(replay(grid,bars,picks,step,cost))
    return dict(vs_spy=round(100*median(r["vs_spy"] for r in rows),3),
                vs_unrestricted=round(100*median(r["vs_rotation"] for r in rows),3),
                wins=sum(r["vs_spy"]>1e-10 for r in rows),
                ties=sum(abs(r["vs_spy"])<=1e-10 for r in rows),
                drawdown_gap=round(100*median(r["drawdown_gap"] for r in rows),3))


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    step = strategy["rebalance_sessions"]
    for days,bars in (early(strategy["symbols"]),recent(strategy)):
        picks = dict(signals(days,bars,strategy))
        grid = [d for d in picks if d >= "2007"]
        for name, group in episodes(grid,bars,picks,step,10).items():
            gaps = [r[2] for r in group]
            print(grid[0],name,len(gaps),sum(g>0 for g in gaps),
                  round(mean(gaps),3) if gaps else None,round(median(gaps),3) if gaps else None)
            if name == "joint":
                print([(d,s,round(g,2)) for d,s,g in group])
        for first,end in [("2007","2012"),("2012","2017"),("2017","2022"),("2022","2027")]:
            sub = [d for d in grid if first <= d < end]
            if sub:
                for cost in (10,30):
                    print(sub[0],cost,evaluate(sub,bars,picks,step,cost),flush=True)
        if grid[0].startswith("2017"):
            for year in range(2017,2027):
                # Keep all price paths and decision dates, disable only new
                # commodity allocations at scheduled rebalances in one year.
                masked = {d:(a,"SPY" if d.startswith(str(year)) else b)
                          for d,(a,b) in picks.items()}
                print("skip",year,evaluate(grid,bars,masked,step,10)["vs_spy"])
            print("full",evaluate(grid,bars,picks,step,10))
            print("recent excluding 2022",evaluate([d for d in grid if d >= "2023"],
                                                   bars,picks,step,10))
