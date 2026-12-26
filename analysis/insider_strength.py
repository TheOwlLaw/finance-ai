"""Exploratory insider purchase and prior relative strength comparison."""
from bisect import bisect_left
from collections import defaultdict
import json
from statistics import mean, median

from analysis.holding_size import ROOT, summarize
from finance_ai.insider_experiment import daily_prices
from finance_ai.strategy_experiment import digest


def classify(stock, spy, days, end):
    # end is exclusive, so a filing-day price can never enter the signal.
    if end < 21 or any(d not in stock for d in days[end-21:end]):
        return "unknown"
    a, b = days[end-21], days[end-1]
    return ("leader" if stock[b]["c"] / stock[a]["c"] >
            spy[b]["c"] / spy[a]["c"] else "other")


def prior(stock, spy, days, end, bps):
    # Earlier 20-session windows with one skipped session before entry.
    # Finish before even the start of the event's momentum lookback.
    fee = (10000 - bps) / (10000 + bps)
    for stop in range(end - 21, 41, -20):
        if classify(stock, spy, days, stop - 21) != "leader":
            continue
        a, b = days[stop-20], days[stop-1]
        if a in stock and b in stock:
            yield stock[b]["c"] / stock[a]["o"] * fee - spy[b]["c"] / spy[a]["o"]


def main():
    study = json.loads((ROOT / "results.json").read_bytes())
    bars = {p.stem: json.loads(p.read_bytes())["bars"] for p in (ROOT / "prices").glob("*.json")}
    if digest(bars) != study["prices_hash"]:
        raise ValueError("Price archive changed")
    prices = {s: daily_prices(data) for s, data in bars.items()}
    spy = prices["SPY"]
    days = sorted(spy)
    for period, cases in study["periods"].items():
        for case in cases.values():
            fee = case["one_way_cost_bps"]
            groups, diffs = defaultdict(list), []
            for row in case["outcomes"]:
                stock = prices[row["symbol"]]
                end = bisect_left(days, row["filing_date"])
                if row["entry_session"] <= row["filing_date"]:
                    raise ValueError("Unexpected entry")
                label = classify(stock, spy, days, end)
                groups[label].append(row)
                if label == "leader" and row["excess_return"] is not None:
                    controls = list(prior(stock, spy, days, end, fee))
                    if controls:
                        diffs.append(row["excess_return"] - mean(controls))
            for label, rows in sorted(groups.items()):
                print(period, fee, label, *summarize(rows))
            if diffs:
                print("matched", len(diffs), round(100*mean(diffs), 2),
                      round(100*median(diffs), 2), "wins", sum(x > 0 for x in diffs))


if __name__ == "__main__":
    main()
