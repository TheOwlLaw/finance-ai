"""Offline replay of first eligible stock/SPY asks and one-minute persistence."""
from datetime import datetime, timedelta

from analysis.filing_spy import compare, read_sample
from analysis.filing_window import GROUPS, NY, first_asks


def drift(stocks, start, end):
    if any("error" in start[s] for s in (*stocks, "SPY")):
        return None

    def change(s):
        return end[s]["ask"] / start[s]["ask"] - 1

    return round(10000 * (sum(map(change, stocks)) / len(stocks) - change("SPY")), 2)


def replay(samples, opening):
    if any(point is None for point in samples):
        raise ValueError("Missing archive, cannot establish first eligible minute")
    full, _ = first_asks(samples, opening)
    screens = [compare(point) for point in samples]
    rows = {}
    for stocks, refs in GROUPS:
        name = " + ".join(stocks)
        row = rows[name] = dict(full_minute=full.get(refs[0], {}).get("minute"),
                                minute=None, next_check="no entry")
        for i, screen in enumerate(screens):
            if screen[name]["entry_failures"]:
                continue
            row.update(minute=35+i, vs_0935_bp=drift(stocks, samples[0], samples[i]))
            if i+1 == len(samples):
                row["next_check"] = "outside window"
            elif screens[i+1][name]["entry_failures"]:
                row["next_check"] = "failed"
            else:
                row.update(next_check="passed", next_bp=drift(stocks, samples[i], samples[i+1]))
            break
    return rows


if __name__ == "__main__":
    for day in range(14, 19):
        opening = datetime(2026, 12, day, 9, 30, tzinfo=NY)
        samples = [read_sample(opening + timedelta(minutes=i)) for i in range(5, 15)]
        for name, row in replay(samples, opening).items():
            print(opening.date(), name, row)
