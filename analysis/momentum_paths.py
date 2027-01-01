"""Replay historical joint returns against a fixed pre-entry momentum window."""
from collections import Counter
from pathlib import Path
import json
from math import isfinite

from finance_ai.breadth_credit import load_panel
from finance_ai.momentum_context import load_context
from finance_ai.strategy_experiment import choose_target, digest, normalize_bars

DAY = "2026-12-23"
PIN = "904604da740cca3c7e522e95b4ca55815c701062c7ca4d7fe75568f3dfb26073"


def project(current, prior, strategy):
    n, hold = strategy["lookback"], strategy["rebalance_sessions"]
    history = {}
    for s in strategy["symbols"]:
        if (len(current[s]) != n+1 or len(prior[s]) != hold+1 or
                any(not isfinite(v) or v <= 0 for v in current[s]+prior[s])):
            raise ValueError("Incomplete or invalid prices")
        history[s] = current[s].copy()
    picks = []
    for step in range(1, hold+1):
        for s in history:
            history[s].append(current[s][-1]*(prior[s][step]/prior[s][0]))
        picks.append(choose_target(history, strategy))
    return picks


def replay(current, days, bars, strategy, offset):
    hold = strategy["rebalance_sessions"]
    if len(days) <= hold+offset or days != sorted(set(days)) or not 0 <= offset < hold or days[-1] >= DAY:
        raise ValueError("Invalid historical schedule")
    for end in range(len(days)-offset, hold, -hold):
        window = days[end-hold-1:end]
        prior = {s:[bars[s][d]["c"] for d in window] for s in strategy["symbols"]}
        yield project(current, prior, strategy)


def main():
    context = load_context(Path("."), DAY, PIN)
    import_data = Path("research_runs/cross-market-shadow-v1")/(DAY+".json")
    payload = json.loads(import_data.read_bytes())["payload"]
    if digest(payload) != PIN:
        raise ValueError("Snapshot changed")
    _, _, _, strategy, days, bars, _ = load_panel()
    if strategy != payload["strategy"]:
        raise ValueError("Strategy mismatch")
    current_days, panel = normalize_bars(payload["bars"], strategy["symbols"], "SPY")
    current = {s:[panel[s][d]["c"] for d in current_days[-127:]] for s in strategy["symbols"]}
    leader = choose_target(current, strategy)
    if leader != context["original"]:
        raise ValueError("Leader mismatch")
    fractions = []
    for offset in range(21):
        paths = list(replay(current, days, bars, strategy, offset))
        final = Counter(path[-1] for path in paths)
        fractions.append(final[leader]/len(paths))
        if not offset:
            print(days[0], days[-1], leader, len(paths), final)
            print("Uninterrupted", sum(all(s == leader for s in path) for path in paths))
            print("Still leading", {i:sum(path[i-1] == leader for path in paths) for i in (1,5,10,15,21)})
    print("Final retention range", min(fractions), max(fractions))


if __name__ == "__main__":
    main()
