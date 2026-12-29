"""Research only. Switch QQQ to SPY based on one prior rebalance period."""
from statistics import mean, median

from analysis.selector_horizon import BLOCKS, calls, early, orders, panel, read, simulate, votes


def spread(history, bars):
    if len(history) != 22 or sorted(set(history)) != history:
        raise ValueError("Expected 22 ordered prior closes")
    def ratio(symbol):
        prices = bars[symbol]
        return prices[history[-1]]["c"] / prices[history[0]]["c"]
    return 100 * (ratio("QQQ") - ratio("SPY"))


def switch(grid, bars, schedule, indices, after_lead=False):
    result = schedule.copy()
    for day, (symbol, flag) in schedule.items():
        if symbol != "QQQ":
            continue
        i = indices[day]
        if i < 22 or grid[i] != day:
            raise ValueError("Missing prior closes")
        gap = spread(grid[i-22:i], bars)
        if (gap > 0 if after_lead else gap < 0):
            result[day] = ("SPY", flag)
    return result


def replay(days, bars, plan, fee, after_lead=False):
    strategy = plan["strategy"]
    length, step = plan["evaluation_sessions"], strategy["rebalance_sessions"]
    picks = dict(calls(days, bars, strategy))
    grid = [d for d in picks if d >= "2007"]
    indices = {d:i for i,d in enumerate(grid)}
    daily = dict(votes(grid, bars, picks, step, fee))
    for i in range(BLOCKS*step+step-1, len(grid)-length+1):
        window = grid[i:i+length]
        original = orders(grid, picks, daily, i, length, step)
        modified = switch(grid, bars, original, indices, after_lead)
        base = simulate(window, bars, original, fee)
        new = simulate(window, bars, modified, fee)["base"]["net"]
        yield (original != modified, 100*(new-base["base"]["net"]),
               100*(new-base["spy"]["net"]), 100*(base["base"]["net"]-base["spy"]["net"]))


if __name__ == "__main__":
    plan = read("config/paper_trial_v1.json")
    for source in (early, panel):
        days, bars = source(plan["strategy"]["symbols"])
        print(days[-1], spread(days[-22:], bars))
        for fee, after_lead in ((10,False),(30,False),(10,True),(30,True)):
            rows = list(replay(days, bars, plan, fee, after_lead))
            changed = [r[1] for r in rows if r[0]]
            n = plan["evaluation_sessions"]
            offsets = [mean(r[1] for r in rows[i::n]) for i in range(n)]
            print(fee, "lead" if after_lead else "lag", len(rows), len(changed),
                  "changed win %, mean gap, positive offsets, range, original and new SPY win %")
            print(*(round(x, 4) for x in (100*mean(g>1e-9 for g in changed), mean(changed),
                  sum(g>1e-9 for g in offsets), min(offsets), median(offsets), max(offsets),
                  100*mean(r[3]>1e-9 for r in rows), 100*mean(r[2]>1e-9 for r in rows))))
