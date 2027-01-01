"""Research only. Switch weak daily relative breadth to SPY at rebalance."""
from pathlib import Path
from analysis.leader_lag import calls, compare, early, recent, read
from finance_ai.afternoon_breadth import load
from finance_ai.strategy_experiment import normalize_bars, choose_target


def wins(asset, spy, step):
    if len(asset) != len(spy) or len(asset) <= step or step < 1:
        raise ValueError("Need aligned closes and a starting close")
    return sum(asset[i]*spy[i-1] > spy[i]*asset[i-1] for i in range(-step, 0))


def switches(days, bars, strategy):
    step = strategy["rebalance_sessions"]
    index = {d:i for i,d in enumerate(days)}
    for day, (symbol, _) in calls(days, bars, strategy):
        i = index[day]
        def closes(s):
            return [bars[s][d]["c"] for d in days[i-step-1:i]]
        weak = symbol not in (None, "SPY") and 2*wins(closes(symbol), closes("SPY"), step) < step
        yield day, (symbol, weak)


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    step = strategy["rebalance_sessions"]
    for days, bars in (early(strategy["symbols"]), recent(strategy)):
        picks = dict(switches(days, bars, strategy))
        grid = [d for d in picks if d >= "2007"]
        dbc = {d:(s, weak and s == "DBC") for d,(s, weak) in picks.items()}
        print("DBC only", compare(grid, bars, dbc, step, 10, False))
        for cost in (10, 30):
            print(grid[0], grid[-1], cost, compare(grid, bars, picks, step, cost, False))
    p = load(Path("research_runs/cross-market-shadow-v1/2026-12-28.json"))
    days, bars = normalize_bars(p["bars"], strategy["symbols"], "SPY")
    h = {s:[bars[s][d]["c"] for d in days] for s in strategy["symbols"]}
    leader = choose_target(h, strategy)
    if leader not in (None, "SPY"):
        print(days[-1], leader, wins(h[leader], h["SPY"], step), step)
    # Research output only. No changes to the registered strategy.
