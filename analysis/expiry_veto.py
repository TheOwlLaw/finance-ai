"""Compare the registered momentum schedule with a cash veto on expiring signals."""
from pathlib import Path
from statistics import median

from finance_ai.expiring_momentum import expiring, read
from finance_ai.rotation_replay import panel
from finance_ai.strategy_experiment import choose_target


def decisions(days, bars, strategy):
    result = {}
    for i in range(126, len(days) - 1):
        history = {s: [bars[s][d]["c"] for d in days[i-126:i+1]] for s in strategy["symbols"]}
        result[days[i+1]] = (choose_target(history, strategy), expiring(history, strategy))
    return result


def simulate(days, bars, schedule, bps):
    if not days or days[0] not in schedule or not 0 <= bps < 10000:
        raise ValueError("Missing first decision or invalid cost")
    results = {}
    fee = bps / 10000
    for name in ("base", "veto", "spy"):
        units = peak = 1.0
        drawdown = 0.0
        held = None
        trades = 0
        for day in days:
            if day in schedule:
                pick, expires = schedule[day]
                target = "SPY" if name == "spy" else (None if name == "veto" and expires else pick)
                if target != held:
                    if held:
                        units *= bars[held][day]["o"] * (1 - fee)
                        trades += 1
                    if target:
                        units /= bars[target][day]["o"] * (1 + fee)
                        trades += 1
                    held = target
            equity = units * bars[held][day]["c"] if held else units
            if day == days[-1] and held:
                equity *= 1 - fee
                trades += 1
            peak = max(peak, equity)
            drawdown = min(drawdown, equity / peak - 1)
        results[name] = dict(net=equity - 1, drawdown=drawdown, trades=trades)
    return results


def main():
    strategy = read("config/paper_trial_v1.json")["strategy"]
    days, bars, checksum = panel(Path("research_runs/dollar-filter-v1"), strategy["symbols"])
    entries = decisions(days, bars, strategy)
    print(days[-1], checksum)
    for start, end in [("2017", "2023"), ("2023", "2027"), ("2017", "2026-12-14"), ("2017", "2027")]:
        sample = [d for d in days if start <= d < end and d in entries]
        for cost in (10, 30):
            runs = []
            events = []
            for offset in range(21):
                schedule = {d: entries[d] for d in sample[offset::21]}
                events.append(sum(bool(v) for _, v in schedule.values()))
                runs.append(simulate(sample[offset:], bars, schedule, cost))
            print(sample[0], sample[-1], cost, "affected", sum(bool(e) for e in events),
                  "events", sum(events), "wins ties losses vs base, SPY, DD")
            for metric, ref in [("net", "base"), ("net", "spy"), ("drawdown", "base")]:
                gaps = [r["veto"][metric] - r[ref][metric] for r in runs]
                print(sum(g > 1e-12 for g in gaps), sum(abs(g) <= 1e-12 for g in gaps),
                      sum(g < -1e-12 for g in gaps), round(100 * median(gaps), 3))


if __name__ == "__main__":
    main()
