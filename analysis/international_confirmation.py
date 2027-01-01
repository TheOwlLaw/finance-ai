"""Does international confirmation improve a US trend switch? Research only."""
from pathlib import Path
from statistics import median

from analysis.leader_lag import early, recent, read, simulate, choose_target
from finance_ai.afternoon_breadth import load
from finance_ai.strategy_experiment import normalize_bars


def signals(history, strategy):
    if any(len(history[s]) != strategy["lookback"] + 1 for s in strategy["symbols"]):
        raise ValueError("Incomplete lookback")
    leader = choose_target(history, strategy)
    weak = {s for s, prices in history.items() if prices[-1] <= prices[0]}
    return dict(rotation=leader, domestic=leader if "SPY" in weak else "SPY",
                global_check=leader if {"SPY", "EFA", "EEM"} <= weak else "SPY")


def decisions(days, bars, strategy):
    width = strategy["lookback"] + 1
    for i in range(width, len(days)):
        prior = days[i-width:i]
        yield days[i], signals({s: [bars[s][d]["c"] for d in prior]
                                for s in strategy["symbols"]}, strategy)


def compare(picks, bars, step, cost):
    grid = [d for d in picks if d >= "2007"]
    rows = []
    for offset in range(step):
        window = grid[offset:offset + ((len(grid)-offset)//step)*step]
        if not window:
            raise ValueError("Short sample")
        dates = window[::step]
        results = {}
        for name in picks[window[0]]:
            schedule = {d: (picks[d][name], False) for d in dates}
            run = simulate(window, bars, schedule, cost)
            results[name] = run["base"]
            results["spy"] = run["spy"]
        alt = results["global_check"]
        rows.append({k: (result["net"] < alt["net"]-1e-10,
                         100*(alt["net"]-result["net"]),
                         100*(alt["drawdown"]-result["drawdown"]))
                     for k, result in results.items() if k != "global_check"})
    for key in rows[0]:
        wins, gap, risk = zip(*(row[key] for row in rows))
        print(cost, key, sum(wins), round(median(gap), 2), round(median(risk), 2))


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for days, bars in (early(strategy["symbols"]), recent(strategy)):
        picks = dict(decisions(days, bars, strategy))
        print(days[0], days[-1])
        for cost in (10, 30):
            compare(picks, bars, strategy["rebalance_sessions"], cost)
    record = load(Path("research_runs/cross-market-shadow-v1/2026-12-28.json"))
    days, bars = normalize_bars(record["bars"], strategy["symbols"], "SPY")
    history = {s: [bars[s][d]["c"] for d in days[-strategy["lookback"]-1:]]
               for s in strategy["symbols"]}
    print(days[-1], signals(history, strategy))
