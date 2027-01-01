"""Attribute selector gains by realized QQQ leadership. Never use outcomes as signals."""
from statistics import median, mean
from analysis.selector_horizon import early, panel, read, outcomes


def attribution(rows, length):
    if length < 1 or len(rows) < length:
        raise ValueError("Need all starting offsets")
    for offset in range(length):
        trials = rows[offset::length]
        if any(a["end"] >= b["start"] for a, b in zip(trials, trials[1:])):
            raise ValueError("Overlapping trials")
        for leader in ("SPY", "QQQ"):
            selected = [r for r in trials if r[leader] < r["QQQ" if leader == "SPY" else "SPY"] - 1e-9]
            if selected:
                yield dict(offset=offset, leader=leader, n=len(selected),
                           beat_spy=100*mean(r["SPY"] > 1e-9 for r in selected),
                           spy_gap=mean(r["SPY"] for r in selected),
                           qqq_gap=mean(r["QQQ"] for r in selected))


if __name__ == "__main__":
    plan = read("config/paper_trial_v1.json")
    for source in (panel, early):
        days, bars = source(plan["strategy"]["symbols"])
        for fee in (10, 30):
            trials = list(outcomes(days, bars, plan, fee))
            stats = list(attribution(trials, plan["evaluation_sessions"]))
            for leader in ("SPY", "QQQ"):
                group = [r for r in stats if r["leader"] == leader]
                print(trials[0]["start"], trials[-1]["end"], fee, leader, len(group))
                for k in ("n", "beat_spy", "spy_gap", "qqq_gap"):
                    vals = [r[k] for r in group]
                    print(k, *(round(f(vals), 3) for f in (min, median, max)))
