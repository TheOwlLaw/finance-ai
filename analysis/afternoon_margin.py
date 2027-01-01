"""Read-only afternoon breadth sensitivity study. No prospective inputs."""
from statistics import fmean, median

from finance_ai.afternoon_history import ROOT, load, verify


def choose(leaders):
    if type(leaders) is not int or not 0 <= leaders <= 11:
        raise ValueError("Expected a count of eleven sectors")
    if leaders in (5, 6):
        return "SPY"
    return "RSP" if leaders > 6 else "QQQ"


def report(rows):
    original, fallback, excess, changes = [], [], [], []
    for row in rows:
        if row["status"] != "measured":
            raise ValueError("Missing quote pair")
        prices = row["returns"]
        pick = choose(row["leaders"])
        base = prices[row["target"]] * 10000
        alt = prices[pick] * 10000
        original.append(base)
        fallback.append(alt)
        excess.append(alt - prices["SPY"] * 10000)
        if pick == "SPY":
            changes.append(alt - base)
    return dict(n=len(rows), switches=len(changes), improved=sum(x > 0 for x in changes),
                original=fmean(original), fallback=fmean(fallback), excess=fmean(excess),
                lift=fmean(fallback) - fmean(original),
                median_switch=median(changes) if changes else None,
                lift_without_best=(sum(changes) - max(changes)) / (len(rows) - 1)
                if changes and len(rows) > 1 else None)


if __name__ == "__main__":
    rows = []
    for path in sorted(ROOT.glob("????-??-??.json")):
        row = load(path)
        verify(row, path.stem)
        rows.append(row)
    if len(rows) != 63 or [rows[i]["day"] for i in (0, 42, 43, 62)] != [
            "2026-09-17", "2026-11-16", "2026-11-17", "2026-12-16"]:
        raise ValueError("Unexpected historical sample")
    for sample in (rows[:43], rows[43:], rows):
        print(sample[0]["day"], {k: round(v, 3) if isinstance(v, float) else v
                                 for k, v in report(sample).items()})
