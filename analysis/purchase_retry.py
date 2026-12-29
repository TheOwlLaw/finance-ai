"""Historical liquidity retry. Preserve the original SPY clock and weights."""
from datetime import timedelta
from statistics import mean

from analysis.purchase_quotes import clients, evaluate, point_reason, sample, snapshot, stamp


def compare(names, entry, retry, end, first, second, last):
    if not entry < retry < end:
        raise ValueError("Invalid retry time")
    base = evaluate(names, entry, end, first, last)
    added = [s for s in base["rejected"] if point_reason(second, s, retry) == "pass"]
    result = dict(initial=base["entered"], added=len(added), base_pp=base["gap_pp"],
                  retry_pp=None)
    if (base["gap_pp"] is None or point_reason(second, "SPY", retry) != "pass"
            or any(point_reason(last, s, end) != "pass" for s in added)):
        return result
    # Replace just the cash sleeves, keeping the full-period SPY return.
    gains = [last[s]["bid"] / second[s]["ask"] * .999 / 1.001 - 1 for s in added]
    result["retry_pp"] = base["gap_pp"] + 100 * sum(gains) / len(names)
    return result


def run():
    root, key, source, groups = sample()
    market = clients()[1]
    rows = []
    for day in source["calendar"]:
        if day["date"] not in groups:
            continue
        names = sorted(groups[day["date"]])
        opening = stamp(day, "open")
        times = (opening + timedelta(minutes=7), opening + timedelta(minutes=30),
                 stamp(day, "close") - timedelta(seconds=5))
        quotes = [snapshot(root, key, market, names, t) for t in times]
        row = compare(names, *times, *quotes)
        print(day["date"], row, flush=True)
        rows.append(row)
    if len(rows) != len(groups) or any(r["retry_pp"] is None for r in rows):
        raise ValueError("Incomplete quote comparison")
    print({k: mean(r[k] for r in rows) for k in ("base_pp", "retry_pp")})


if __name__ == "__main__":
    run()
