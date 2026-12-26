"""Does switching a positive but lagging momentum leader to SPY generalize?"""
from statistics import mean, median

from analysis.early_cycles import history as early
from analysis.expiry_veto import simulate
from analysis.momentum_neighbors import history as recent
from finance_ai.expiring_momentum import read
from finance_ai.strategy_experiment import choose_target


def signal(history, strategy):
    leader = choose_target(history, strategy)
    if leader in (None, "SPY"):
        return leader, False
    index = -strategy["rebalance_sessions"] - 1
    def growth(s):
        return history[s][-1] / history[s][index]
    return leader, 1 < growth(leader) < growth("SPY")


def calls(days, bars, strategy):
    n = strategy["lookback"]
    for i in range(n+1, len(days)):
        history = {s: [bars[s][d]["c"] for d in days[i-n-1:i]] for s in strategy["symbols"]}
        yield days[i], signal(history, strategy)


def episodes(grid, bars, picks, step, cost):
    """First eligible entry after each completed hold. Both legs pay equal fees."""
    gaps = []
    available = 0
    for i, day in enumerate(grid):
        symbol, eligible = picks[day]
        if i < available or not eligible or i+step > len(grid):
            continue
        end = grid[i+step-1]
        def growth(s):
            return bars[s][end]["c"]/bars[s][day]["o"]
        gap = 100*(growth(symbol)-growth("SPY"))*(10000-cost)/(10000+cost)
        gaps.append(gap)
        available = i+step
    return dict(n=len(gaps), leader_wins=sum(g>0 for g in gaps),
                mean_pp=round(mean(gaps), 3) if gaps else None,
                median_pp=round(median(gaps), 3) if gaps else None)


def compare(grid, bars, picks, step, cost, exclude_dbc):
    rows = []
    for offset in range(step):
        window = grid[offset:offset+step*((len(grid)-offset)//step)]
        if not window:
            raise ValueError("Insufficient full rotations")
        base = {d: (picks[d][0], False) for d in window[::step]}
        alt = {d: ("SPY", False) if picks[d][1] and not (exclude_dbc and s == "DBC")
               else (s, False) for d, (s, _) in base.items()}
        ref = simulate(window, bars, base, cost)
        result = simulate(window, bars, alt, cost)["base"]
        rows.append((sum(base[d] != alt[d] for d in base),
                     result["net"] - ref["base"]["net"],
                     result["net"] - ref["spy"]["net"],
                     result["drawdown"] - ref["base"]["drawdown"]))
    return dict(zip(("switches", "vs_base_pp", "vs_spy_pp", "drawdown_change_pp"),
                    [round(median(col)*(100 if i else 1), 2)
                     for i, col in enumerate(zip(*rows))]),
                better=sum(r[1] > 1e-10 for r in rows),
                worse=sum(r[1] < -1e-10 for r in rows))


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for days, bars in (early(strategy["symbols"]), recent(strategy)):
        picks = dict(calls(days, bars, strategy))
        grid = [d for d in picks if d >= "2007"]
        print(grid[0], grid[-1])
        print(episodes(grid, bars, picks, 21, 10))
        for cost in (10, 30):
            for exclude in (False, True):
                print(cost, "except DBC" if exclude else "all",
                      compare(grid, bars, picks, strategy["rebalance_sessions"], cost, exclude))
