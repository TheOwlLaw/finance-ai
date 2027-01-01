"""Independent quote screen for recovered December 18 filings."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
import json

from analysis.form4_constraints import point_reason
from analysis.form4_midmorning import latest, normalize
from analysis.form4_recover import ARCHIVE, Settings, daily_index, load, store
from analysis.form4_recovery_report import classify
from finance_ai.form4_forward import clients
from finance_ai.form4_screen import assess, stamp, BUFFER
from finance_ai.timeutils import parse_timestamp, utc_now

OUT = Path("research_runs/form4-recovered-screen-20261221")


def candidates(groups, checksum, mapping, start, stop):
    picks = defaultdict(dict)
    for path in sorted(ARCHIVE.glob("*.json")):
        key = path.stem.split("-")[0]
        if key not in groups:
            continue
        item = load(path)
        if (item["key"] != key or item["cik"] not in groups[key]
                or item.get("index_sha", checksum) != checksum):
            raise ValueError("Unexpected filing")
        label, value = classify(item, mapping)
        symbol = item["result"]["symbol"]
        if (label == "Direct screen" and symbol != "SPY"
                and start <= parse_timestamp(item["accepted"]) <= parse_timestamp(item["checked"]) < stop):
            if key in picks[symbol]:
                raise ValueError("Duplicate accession")
            picks[symbol][key] = (value, item["result"]["owner"])
    return picks


def times(day):
    return {"Entry": stamp(day, "open") + timedelta(minutes=5),
            "Exit": stamp(day, "close") - timedelta(seconds=5)}


def evaluate(symbol, evidence, calendar):
    if sorted(evidence["days"]) != [day["date"] for day in calendar]:
        raise ValueError("Wrong dates")
    counts = {"Entry": 0, "Exit": 0}
    for day in calendar:
        for label, when in times(day).items():
            pair = evidence["days"][day["date"]][label]
            counts[label] += point_reason(pair, symbol, when) == "pass"
    return dict(**assess(symbol, **evidence), **counts)


def main():
    broker, market = clients()
    calendar = broker.calendar("2026-12-14", "2026-12-21")
    if [d["date"] for d in calendar] != ["2026-12-" + d for d in ("14", "15", "16", "17", "18", "21")]:
        raise ValueError("Unexpected calendar")
    start = stamp(calendar[-2], "open") - BUFFER
    cutoff = stamp(calendar[-1], "open") - BUFFER
    groups, checksum = daily_index(date(2026, 12, 18), Settings.from_env().user_agent)
    mapping = defaultdict(set)
    for r in json.loads(Path("data/ownership_tickers.json").read_bytes()).values():
        mapping[r["ticker"]].add(int(r["cik_str"]))
    picks = candidates(groups, checksum, mapping, start, min(cutoff, utc_now()))
    OUT.mkdir(exist_ok=True)
    missing = [s for s in sorted(picks) if not (OUT / (s + ".json")).exists()]
    if missing and utc_now() < cutoff:
        days = {s: {} for s in missing}
        for day in calendar[:-1]:
            for label, when in times(day).items():
                batch = latest(market, when, missing)
                for s in missing:
                    days[s].setdefault(day["date"], {})[label] = {
                        name: normalize(batch.get(name)) for name in (s, "SPY")}
        for s in missing:
            asset = broker.asset(s)
            if utc_now() >= cutoff:
                break
            evidence = dict(asset={k: asset[k] for k in ("symbol", "tradable", "fractionable")}, days=days[s])
            evaluate(s, evidence, calendar[:-1])
            store(OUT / (s + ".json"), evidence)
    for s, filings in sorted(picks.items()):
        path = OUT / (s + ".json")
        row = evaluate(s, load(path), calendar[:-1]) if path.exists() else "Not assessed"
        owners = {int(owner) for _, owner in filings.values() if owner and owner.isdigit() and int(owner)}
        total = sum((value for value, _ in filings.values()), Decimal(0))
        print(s, "filings", len(filings), "identified owners", len(owners), "reported", total, row)


if __name__ == "__main__":
    main()
