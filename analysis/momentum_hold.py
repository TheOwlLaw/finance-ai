"""Compare overlapping DBC and SPY starts at observed IEX rechecks."""
from datetime import date, timedelta
from math import isfinite
from pathlib import Path
from statistics import median

from analysis.momentum_entry import read_capture, first_pair, SYMBOLS
from finance_ai.open_distributions import PIN, load
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import parse_timestamp

DATES = ["2026-12-"+d for d in "10 11 14 15 16 17 18 21 22 23".split()]


def returns(start, end, entry, exit_quotes, actions, bps):
    if not start < end or not 0 <= bps < 10000:
        raise ValueError("Invalid holding period or cost")
    rates = dict.fromkeys(SYMBOLS, 0.)
    seen = set()
    for kind, action in actions:
        s = action["symbol"]
        if s not in rates:
            continue
        if not action["id"] or action["id"] in seen or kind != "cash_dividends":
            raise ValueError("Review corporate action")
        seen.add(action["id"])
        if date.fromisoformat(start) < date.fromisoformat(action["ex_date"]) <= date.fromisoformat(end):
            rate = float(action["rate"])
            if not isfinite(rate) or rate <= 0 or action.get("special") is not False:
                raise ValueError("Review dividend")
            rates[s] += rate
    fee = bps/10000
    result = {}
    for s in SYMBOLS:
        ask, bid = entry[s][1], exit_quotes[s][0]
        if not all(isfinite(v) and v > 0 for v in (ask, bid)):
            raise ValueError("Invalid price")
        result[s] = 100*((bid*(1-fee)+rates[s])/(ask*(1+fee))-1)
    return result


def checkpoints():
    points = {}
    for suffix in ("44372c11a59718ec", "57645d9938d12e3a"):
        data, plan = read_capture(Path(f"research_runs/opening-quotes-{suffix}.json"))
        for day, row in data["days"].items():
            legs = row["legs"]
            second = first_pair(legs, plan["max_mark_skew_seconds"])
            if day in points or second is None:
                raise ValueError("Missing or repeated quote pair")
            when = parse_timestamp(row["first"]) + timedelta(seconds=second)
            pair = {s: legs[s]["observations"][second] for s in SYMBOLS}
            if any(not 0 < (when-parse_timestamp(q[2])).total_seconds() <= plan["max_quote_age_seconds"]
                   for q in pair.values()):
                raise ValueError("Invalid quote timing")
            points[day] = pair
    if sorted(points) != DATES:
        raise ValueError("Session mismatch")
    return points, plan["cost_bps_each_fill"]


def main():
    points, bps = checkpoints()
    record = load(Path("research_runs/momentum-entry-match/actions-dec23.json"))
    if (record["registration"] != PIN or
            digest(record) != "db7a15cef760442b0ea2f9c859307d4306b01b3e2ac73bf96a14c6f2ed5288a5"):
        raise ValueError("Unverified action snapshot")
    gaps = []
    for start in DATES[:-1]:
        end = DATES[-1]
        row = returns(start, end, points[start], points[end], record["actions"], bps)
        gaps.append(row["DBC"]-row["SPY"])
        print(start, *(round(v, 4) for v in (row["DBC"], row["SPY"], gaps[-1])))
    print("Median gap pp", median(gaps), "ahead", sum(g > 0 for g in gaps))
    adjacent = []
    for start, end in zip(DATES, DATES[1:]):
        row = returns(start, end, points[start], points[end], record["actions"], bps)
        adjacent.append(row["DBC"]-row["SPY"])
    print("Adjacent gaps pp", [round(v, 4) for v in adjacent],
          "median", median(adjacent), "ahead", sum(g > 0 for g in adjacent))


if __name__ == "__main__":
    main()
