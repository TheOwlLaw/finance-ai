"""Does buying the flat-price projected leader early improve returns?"""
from statistics import mean, median
from analysis.leader_lag import early, recent, read
from analysis.expiry_veto import simulate
from finance_ai.strategy_experiment import choose_target


def picks(days, bars, strategy):
    n, step = strategy["lookback"], strategy["rebalance_sessions"]
    if not 0 < step <= n-2 or sorted(set(days)) != days:
        raise ValueError("Invalid horizon or calendar")
    # Appending step flat closes leaves the last n-step actual returns.
    shorter = dict(strategy, lookback=n-step)
    for i in range(n+1, len(days)):
        history = {s:[bars[s][d]["c"] for d in days[i-n-1:i]] for s in strategy["symbols"]}
        yield days[i], (choose_target(history,strategy), choose_target(history,shorter))


def episodes(grid, bars, decisions, step, pair=None):
    available = 0
    for i,day in enumerate(grid):
        current, projected = decisions[day]
        if i < available or i+step > len(grid) or current == projected:
            continue
        if pair and (current, projected) != pair:
            continue
        end = grid[i+step-1]
        def net(s):
            return bars[s][end]["c"]/bars[s][day]["o"]*9990/10010-1 if s else 0
        yield day, 100*(net(projected)-net(current)), 100*(net(projected)-net("SPY"))
        available = i+step


def audit(days, bars, strategy):
    decisions = dict(picks(days,bars,strategy))
    grid = [d for d in decisions if d >= "2007"]
    step = strategy["rebalance_sessions"]
    print(grid[0], grid[-1])
    for pair in (None, ("DBC","QQQ")):
        rows = list(episodes(grid,bars,decisions,step,pair))
        print(pair,len(rows),[(sum(v>0 for v in col),round(mean(col),3),round(median(col),3))
                              for col in list(zip(*rows))[1:]])
        if pair and rows:
            gaps = [vs_spy-vs_current for _,vs_current,vs_spy in rows]
            print("DBC vs SPY", sum(g>0 for g in gaps), round(mean(gaps),3),
                  "excluding best", round(mean(sorted(gaps)[:-1]),3) if len(gaps)>1 else None)
            print([r[0] for r in rows])
    for cost in (10,30):
        results = []
        for offset in range(step):
            window = grid[offset:offset+step*((len(grid)-offset)//step)]
            runs = [simulate(window,bars,{d:(decisions[d][j],False) for d in window[::step]},cost)
                    for j in (0,1)]
            base, ahead = (r["base"] for r in runs)
            results.append((ahead["net"]-base["net"],ahead["net"]-runs[0]["spy"]["net"],
                            ahead["drawdown"]-base["drawdown"]))
        print(cost, [(round(100*median(col),2),sum(v>0 for v in col)) for col in zip(*results)])


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for days,bars in (early(strategy["symbols"]),recent(strategy)):
        audit(days,bars,strategy)
