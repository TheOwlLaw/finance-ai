"""Research-only early exit after two consecutive closes below first place."""
from statistics import median

from analysis.early_cycles import history
from analysis.expiry_veto import decisions, simulate
from finance_ai.breadth_credit import load_panel


def schedules(days, picks, hold=21):
    """Each pick is keyed by the opening after its decision close."""
    if not days or len(days) % hold or days != sorted(set(days)):
        raise ValueError("Expected complete ordered blocks")
    original, alternative = {}, {}
    for i, day in enumerate(days):
        leader = picks[day][0]
        if i % hold == 0:
            held = leader
            original[day] = alternative[day] = (held, False)
            misses = 0
        elif held not in (None, "SPY"):
            misses = misses + 1 if leader != held else 0
            if misses == 2:
                held = "SPY"
                alternative[day] = (held, False)
    return original, alternative


def evaluate(days, bars, picks, start, end, cost):
    eligible = [d for d in days if start <= d < end]
    if len(eligible) < 41:
        raise ValueError("Need full rotation across all offsets")
    results = []
    for offset in range(21):
        window = eligible[offset:offset+21*((len(eligible)-offset)//21)]
        fixed, early = schedules(window, picks)
        reference = simulate(window, bars, fixed, cost)
        candidate = simulate(window, bars, early, cost)["base"]
        base = reference["base"]
        results.append(dict(gap=candidate["net"]-base["net"],
                            spy=candidate["net"]-reference["spy"]["net"],
                            drawdown_change=candidate["drawdown"]-base["drawdown"],
                            extra_trades=candidate["trades"]-base["trades"]))
    return results


def main():
    _, _, _, strategy, days, bars, _ = load_panel()
    early_days, early_bars = history(strategy["symbols"])
    for grid, prices, periods in (
        (early_days, early_bars, [("2007", "2017")]),
        (days, bars, [("2017","2024"), ("2024","2027"), ("2017","2027")]),
    ):
        picks = decisions(grid, prices, strategy)
        for start, end in periods:
            for cost in (10,30):
                rows = evaluate(grid, prices, picks, start, end, cost)
                print(start, end, cost, {k:round(median(r[k] for r in rows) *
                      (1 if k == "extra_trades" else 100), 2) for k in rows[0]},
                      "wins", sum(r["gap"] > 0 for r in rows))


if __name__ == "__main__":
    main()
