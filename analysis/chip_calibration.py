"""Chronological calibration check for NVDA using two observed sessions."""
from pathlib import Path
from statistics import mean

from analysis.chip_reversal import FUNDS, history, samples
from finance_ai.chip_report import snapshot
from finance_ai.timeutils import parse_timestamp, utc_now


def labels(row):
    return (row["reversed"], max(row["remaining"].values()) < 0)


def estimate(prior, lead, k=40):
    if k < 1 or len(prior) < k:
        raise ValueError("Insufficient completed windows")
    def distance(row):
        return sum((row["lead"][s]-lead[s])**2 for s in FUNDS[1:])
    neighbors = sorted(prior, key=distance)[:k]
    def rates(rows):
        return [(sum(values)+1)/(len(rows)+2) for values in zip(*(labels(r) for r in rows))]
    return rates(prior), rates(neighbors)


def attach_growth(row, block, prices):
    row["growth"] = {s:prices[s][block[1]]["c"]/prices[s][block[0]]["o"] for s in FUNDS}
    row["tail"] = {s:prices[s][block[-1]]["c"]/prices[s][block[1]]["c"] for s in FUNDS}
    return row


def carry(prior, growth):
    # The remaining close-to-close path includes the overnight gap before day three.
    hits = sum(all(growth["NVDA"]*r["tail"]["NVDA"] < growth[s]*r["tail"][s]
                   for s in FUNDS[1:]) for r in prior)
    return (hits+1)/(len(prior)+2)


def walk(rows, split="2023-01-01", k=40):
    past = []
    for row in rows:
        if past and row["first"] <= past[-1]["first"]:
            raise ValueError("Expected chronological blocks")
        if row["first"] >= split:
            baseline, model = estimate(past, row["lead"], k)
            yield row["first"], baseline, model, labels(row), carry(past, row["growth"])
        past.append(row)


def report(rows):
    points = list(walk(rows))
    positive = {r["first"] for r in rows if min(r["lead"].values()) > 0}
    for label, subset in (("all", points), ("positive", [p for p in points if p[0] in positive])):
        if not subset:
            continue
        print(label, len(subset), end=" ")
        for i in range(2):
            losses = [mean((p[method][i]-p[3][i])**2 for p in subset) for method in (1,2)]
            print(tuple(round(x,5) for x in losses), end=" ")
        print("carry", round(mean((p[4]-p[3][0])**2 for p in subset),5))


if __name__ == "__main__":
    days, prices = history()
    state = snapshot(Path.cwd(), min(utc_now(), parse_timestamp("2026-12-27T00:00:00Z")))
    if state["completed"] != 2 or state["through"] != "2026-12-24":
        raise ValueError("Missing two-day observation")
    for offset in range(5):
        index = {d:i for i,d in enumerate(days)}
        rows = [attach_growth(r, days[index[r["first"]]:index[r["first"]]+5], prices)
                for r in samples(days, prices, offset, observed=2)][::-1]
        print("carry estimate", carry(rows, {s:1+v for s,v in state["returns"].items()}))
        print("offset", offset, "base and conditional", estimate(rows, state["excess"]))
        report(rows)
