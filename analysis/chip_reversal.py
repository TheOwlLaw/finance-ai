"""Post-observation context for the fixed Dec 23 NVDA call, no changes to scoring."""
from pathlib import Path
from statistics import median

from analysis.chip_baseline import history, score, FUNDS
from finance_ai.chip_report import PIN, NAME
from finance_ai.insider_experiment import daily_prices
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import parse_timestamp, utc_now
import json


def reference():
    day = "2026-12-23"
    record = json.loads((Path("research_runs")/NAME/(day+".json")).read_bytes())
    if (record["registration"] != PIN or digest(record["raw"]) != record["sha"]
            or not parse_timestamp("2026-12-23T21:16:00Z") <= parse_timestamp(record["checked"]) <= utc_now()):
        raise ValueError("Unverified first close")
    prices = {s:daily_prices(record["raw"][s]) for s in FUNDS}
    if any(list(p) != [day] for p in prices.values()):
        raise ValueError("Wrong first session")
    return score([day], prices, 10)["excess"]


def samples(days, prices, offset=0, *, observed=1):
    if observed not in range(1, 5):
        raise ValueError("A complete future session is required")
    if days != sorted(set(days)) or not 0 <= offset < 5:
        raise ValueError("Invalid schedule")
    for end in range(len(days)-offset, 4, -5):
        block = days[end-5:end]
        yield dict(first=block[0], lead=score(block[:observed], prices, 10)["excess"],
                   reversed=score(block, prices, 10)["trails_both"],
                   remaining=score(block[observed:], prices, 10)["excess"])


def qualifies(row, threshold):
    return all(row["lead"][s] > 0 and row["lead"][s] >= threshold[s] for s in FUNDS[1:])


def disjoint(days, prices, threshold, *, observed=1):
    starts = {r["first"]:r for offset in range(5) for r in samples(days, prices, offset, observed=observed)}
    i = 0
    while i+5 <= len(days):
        row = starts[days[i]]
        if qualifies(row, threshold):
            yield row
            i += 5
        else:
            i += 1


def summarize(rows, threshold):
    selected = [r for r in rows if qualifies(r, threshold)]
    if not selected:
        return dict(n=0)
    return dict(n=len(selected), reversed=sum(r["reversed"] for r in selected),
                beat_both_later=sum(min(r["remaining"].values()) > 0 for r in selected),
                median_pp={s:round(100*median(r["remaining"][s] for r in selected), 3)
                           for s in FUNDS[1:]})


if __name__ == "__main__":
    import argparse
    from finance_ai.chip_report import snapshot
    parser = argparse.ArgumentParser()
    parser.add_argument("--two-days", action="store_true")
    observed = 2 if parser.parse_args().two_days else 1
    if observed == 2:
        # Fix the as-of time before session three so later scores cannot enter the filter.
        state = snapshot(Path.cwd(), min(utc_now(), parse_timestamp("2026-12-27T00:00:00Z")))
        if state["completed"] != 2 or state["through"] != "2026-12-24":
            raise ValueError("Missing second close")
        threshold = state["excess"]
    else:
        threshold = reference()
    days, prices = history()
    print("Observed sessions", observed, "leads", threshold)
    events = list(disjoint(days, prices, threshold, observed=observed))
    print("First qualifying starts", summarize(events, threshold))
    print("Since 2024", summarize([r for r in events if r["first"] >= "2024"], threshold))
    for offset in range(5):
        rows = list(samples(days, prices, offset, observed=observed))
        print(offset, "positive", summarize(rows, dict.fromkeys(FUNDS[1:], 0)),
              "at least as large", summarize(rows, threshold))
