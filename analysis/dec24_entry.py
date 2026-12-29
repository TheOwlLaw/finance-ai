"""Diagnostic replay of the two Dec 24 calls, separate from their frozen scores."""
from datetime import timedelta
from math import isfinite, isclose
from pathlib import Path
from statistics import mean

from analysis import late_targets, truce_forecast
from finance_ai.afternoon_breadth import load, store
from finance_ai.forecast_outcomes import archive, validate
from finance_ai.form4_forward import clients
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import parse_timestamp, utc_now

OPEN = parse_timestamp("2026-12-24T14:30:00Z")
OFFSETS = range(5, 15)
NAMES = (*late_targets.BASKET, "FXI", "SPY")


def prices(minutes, daily):
    result = {}
    for s in NAMES:
        day, = daily[s]
        if parse_timestamp(day["t"]) != parse_timestamp("2026-12-24T05:00:00Z"):
            raise ValueError("Wrong daily reference")
        quotes = {}
        for bar in minutes[s]:
            stamp = parse_timestamp(bar["t"])
            offset = (stamp-OPEN).total_seconds()/60
            if offset not in OFFSETS or offset in quotes:
                raise ValueError("Invalid minute")
            value = float(bar["o"])
            if not isfinite(value) or value <= 0 or not day["l"] <= value <= day["h"]:
                raise ValueError("Invalid price")
            quotes[offset] = value
        if set(quotes) != set(OFFSETS):
            raise ValueError("Incomplete entry window")
        result[s] = quotes
    return result


def replay(key, raw, quotes):
    score = {"targets": late_targets.score, "fxi": truce_forecast.score}[key]
    baseline = score(raw)["net_excess_pp"]
    results = []
    for offset in OFFSETS:
        shifted = {s:[dict(bars[0], o=quotes[s][offset])] for s,bars in raw.items()}
        results.append(score(shifted)["net_excess_pp"])
    return dict(original=baseline, wins=sum(x>1e-10 for x in results),
                mean=mean(results), low=min(results), high=max(results), by_minute=results)


def report(root):
    records = {key:load(archive(root,key)) for key in ("fxi","targets")}
    for key, record in records.items():
        validate(key, record, utc_now())
    source = digest(records)
    path = root/"research_runs/dec24-entry-v1.json"
    if not path.exists():
        _, market = clients()
        if market.feed != "sip":
            raise ValueError("Expected SIP")
        daily = market.daily_bars_batch(NAMES, late_targets.DAY, late_targets.DAY+"T23:59:59Z")
        minutes = market.adjusted_minutes_batch(NAMES, (OPEN+timedelta(minutes=5)).isoformat(),
                                               (OPEN+timedelta(minutes=14,seconds=59)).isoformat())
        prices(minutes,daily)
        store(path, dict(source=source, minutes=minutes, daily=daily))
    data = load(path)
    if data["source"] != source:
        raise ValueError("Changed source")
    quotes = prices(data["minutes"],data["daily"])
    for record in records.values():
        for s, bars in record["raw"].items():
            if any(not isclose(bars[0][k], data["daily"][s][0][k], rel_tol=1e-8) for k in ("o","c")):
                raise ValueError("Daily prices changed")
    return {key: replay(key, record["raw"], quotes) for key, record in records.items()}


if __name__ == "__main__":
    for key, result in report(Path.cwd()).items():
        print(key, result)
