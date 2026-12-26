"""Separate changing reference prices from new price moves in the paper signal."""
from collections import Counter
import json
from pathlib import Path

from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.strategy_experiment import choose_target, normalize_bars, digest


def path(days, bars, strategy, horizon):
    n = strategy["lookback"]
    symbols = strategy["symbols"]
    if not 0 < horizon <= n or len(days) < n + horizon + 1 or days != sorted(set(days)):
        raise ValueError("Need complete, ordered history")
    result = []
    for offset in range(-horizon, horizon + 1):
        stop = len(days) + offset
        history = {s: [bars[s][d]["c"] for d in days[:stop]] +
                   [bars[s][days[-1]]["c"]] * max(offset, 0) for s in symbols}
        scores = {s: v[-1] / v[-n-1] - 1 for s, v in history.items()}
        pick = choose_target(history, strategy)
        hurdle = max([0.] + [r for s, r in scores.items() if s != pick])
        cushion = 1 - (1 + hurdle) / (1 + scores[pick]) if pick else None
        result.append(dict(offset=offset, anchor=days[stop-n-1], pick=pick,
                           scores=scores, cushion=cushion))
    return result


def main():
    plan = json.loads(Path("config/paper_trial_v1.json").read_bytes())
    strategy = plan["strategy"]
    symbols = strategy["symbols"]
    archive = Path("research_runs/roll-20261218.json")
    if not archive.exists():
        broker, market = clients()
        start, end = "2026-04-01", "2026-12-18"
        days = [r["date"] for r in broker.calendar(start, end)]
        raw = market.daily_bars_batch(symbols, start, end + "T21:00:00Z")
        store(archive, dict(days=days, raw=raw, strategy=strategy))
    payload = load(archive)
    days, bars = normalize_bars(payload["raw"], symbols, "SPY")
    if (days != payload["days"] or days[-1] != "2026-12-18" or payload["strategy"] != strategy
            or any(sorted(bars[s]) != days for s in symbols)):
        raise ValueError("Archive and strategy disagree")
    rows = path(days, bars, strategy, 21)
    print(digest(payload), len(days))
    print("Recent", Counter(r["pick"] for r in rows[1:22]))
    print("Flat", Counter(r["pick"] for r in rows[22:]))
    print(rows[21])
    for i, row in enumerate(rows):
        if i == 0 or row["pick"] != rows[i-1]["pick"] or i == len(rows)-1:
            print(row["offset"], row["anchor"], row["pick"], row["cushion"])


if __name__ == "__main__":
    main()
