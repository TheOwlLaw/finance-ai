"""Does agreement across neighboring momentum horizons help the fixed trial?"""
from pathlib import Path
from statistics import median
import json

from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.strategy_experiment import choose_target, normalize_bars

CACHE = Path("research_runs/momentum-neighbors-20261221.json")
START, END = "2017-01-03", "2026-12-21"


def history(strategy):
    if not CACHE.exists():
        broker, market = clients()
        if market.feed != "sip":
            raise ValueError("Expected SIP")
        days = [r["date"] for r in broker.calendar(START, END)]
        raw = market.daily_bars_batch(strategy["symbols"], START, END+"T23:59:59Z")
        store(CACHE, dict(days=days, raw=raw))
    data = load(CACHE)
    days, bars = normalize_bars(data["raw"], strategy["symbols"], "SPY")
    if days != data["days"] or days[0] != START or days[-1] != END:
        raise ValueError("Incomplete calendar")
    return days, bars


def choices(days, bars, strategy):
    n, step = strategy["lookback"], strategy["rebalance_sessions"]
    if len(days) <= n+step:
        raise ValueError("Insufficient history")
    closes = {s: [bars[s][d]["c"] for d in days[-n-step-1:]] for s in strategy["symbols"]}
    return tuple(choose_target(closes, dict(strategy, lookback=k)) for k in (n-step, n, n+step))


def schedule(days, bars, strategy):
    step = strategy["rebalance_sessions"]
    for i in range(strategy["lookback"]+step, len(days)-1):
        left, pick, right = choices(days[:i+1], bars, strategy)
        alternative = "SPY" if pick and pick != left and pick != right else pick
        yield days[i+1], pick, alternative, None if left is None and right is None else pick


def replay(rows, bars, last, cost):
    wealth = [1., 1., 1., 1.]
    held = [None]*4
    changes = 0
    for day, base, filtered, cash in rows:
        changes += base != cash
        for i, symbol in enumerate((base, filtered, cash, "SPY")):
            if symbol == held[i]:
                continue
            if held[i]:
                wealth[i] *= bars[held[i]][day]["o"] * (1-cost)
            if symbol:
                wealth[i] /= bars[symbol][day]["o"] * (1+cost)
            held[i] = symbol
    for i, symbol in enumerate(held):
        if symbol:
            wealth[i] *= bars[symbol][last]["c"] * (1-cost)
    return changes, *wealth


def main():
    strategy = json.loads(Path("config/paper_trial_v1.json").read_bytes())["strategy"]
    days, bars = history(strategy)
    print(days[-1], choices(days, bars, strategy))
    rows = list(schedule(days, bars, strategy))
    overrides = [(day, pick) for day, pick, _, cash in rows if cash != pick]
    print("cash overrides", overrides, "with full horizon",
          sum(day <= days[-strategy["rebalance_sessions"]] for day, _ in overrides))
    for start in ("2018", "2022", "2025"):
        sample = [r for r in rows if r[0] >= start]
        for cost in (.001, .005):
            books = [replay(sample[i::21], bars, days[-1], cost) for i in range(21)]
            print(start, cost, "median cash overrides", median(b[0] for b in books),
                  "median ending values", [round(median(b[i] for b in books),3) for i in (1,2,3,4)],
                  "SPY fallback beats base", sum(f>b for _,b,f,c,s in books),
                  "cash beats base", sum(c>b for _,b,f,c,s in books),
                  "cash beats SPY", sum(c>s for _,b,f,c,s in books))


if __name__ == "__main__":
    main()
