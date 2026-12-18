"""Explain the binding constraints in archived Form 4 quote screens."""
from collections import Counter
from datetime import datetime
from math import isfinite

from finance_ai.afternoon_breadth import load
from finance_ai.form4_liquidity import inspect
from finance_ai.form4_screen import ROOT, assess
from finance_ai.strategy_experiment import NY
from finance_ai.timeutils import parse_timestamp


def point_reason(pair, symbol, when):
    stock, spy = pair[symbol], pair["SPY"]
    for q in (stock, spy):
        if "error" in q:
            continue
        age = (when - parse_timestamp(q["time"])).total_seconds()
        if not (0 < age <= 15 and 0 < q["bid"] <= q["ask"] and isfinite(q["ask"])):
            raise ValueError("Invalid archived quote")
    if not inspect(spy, spy)[1]:
        return "benchmark"
    if "error" in stock:
        return "unavailable"
    spread, valid = inspect(stock, spy)
    if spread > 15:
        return "spread"
    return "pass" if valid else "skew"


def audit(symbol, asset, days, budget=25):
    original = assess(symbol, asset, days)
    counts = Counter()
    for day, pair in days.items():
        reasons = []
        for label, time in (("Entry", "09:35:00"), ("Exit", "15:59:55")):
            when = datetime.fromisoformat(day + "T" + time).replace(tzinfo=NY)
            reason = point_reason(pair[label], symbol, when)
            counts[label + "_" + reason] += 1
            reasons.append(reason)
        stock = pair["Entry"][symbol]
        affordable = "error" not in stock and stock["ask"] <= budget
        counts["affordable"] += int(affordable)
        if reasons == ["pass", "pass"]:
            counts["pairs"] += 1
            counts["whole"] += int(affordable)
    if counts["pairs"] != original["Passes"]:
        raise ValueError("Screen mismatch")
    counts["added"] = int(asset["tradable"] and not asset["fractionable"]
                          and counts["whole"] >= 3)
    return counts


if __name__ == "__main__":
    folder = ROOT / "2026-12-18"
    symbols = "AKA ASYS ELUT KTTA KWY NBBK NEPH PLUG SMBK VIDA".split()
    totals = Counter()
    for symbol in symbols:
        data = load(folder / (symbol + ".json"))
        if sorted(data["days"]) != ["2026-12-" + d for d in ("11", "14", "15", "16", "17")]:
            raise ValueError("Wrong sample dates")
        counts = audit(symbol, **data)
        totals.update(counts)
        print(symbol, data["asset"]["fractionable"], dict(+counts))
    print(dict(totals))
