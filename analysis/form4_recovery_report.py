"""Audit recovered filings only. All values are reported purchases, never orders."""
import argparse
from collections import defaultdict
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
from time import sleep

from analysis.form4_recover import ARCHIVE, LIMIT, Settings, daily_index, fetch, load, store, verified
from finance_ai.form4_intake import screen
from finance_ai.form4_notes import context, extract
from finance_ai.timeutils import parse_timestamp


def classify(item, mapping):
    result = item["result"]
    if parse_timestamp(item["checked"]) < parse_timestamp(item["accepted"]):
        raise ValueError("Invalid observation time")
    if not result["purchases"]:
        return "No purchases", Decimal(0)
    symbol = result["symbol"]
    if mapping.get(symbol) != {item["cik"]} or item.get("mapped") is False:
        return "Unconfirmed ticker", Decimal(0)
    value = screen(result, item["accepted"])
    if Decimal(item["value"]) != value:
        raise ValueError("Changed purchase screen")
    if value:
        return "Direct screen", value
    if not any(t["direct"] for t in result["purchases"]):
        return "No direct purchases", sum(Decimal(t["shares"]) * Decimal(t["price"])
                                          for t in result["purchases"])
    return "Other excluded", Decimal(0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("day", type=date.fromisoformat)
    parser.add_argument("--notes", action="store_true")
    args = parser.parse_args()
    agent = Settings.from_env().user_agent
    groups, checksum = daily_index(args.day, agent)
    covered = verified(groups)
    mapping = defaultdict(set)
    for r in json.loads(Path("data/ownership_tickers.json").read_bytes()).values():
        mapping[r["ticker"]].add(int(r["cik_str"]))
    counts = defaultdict(int)
    seen = set()
    notes = ARCHIVE / "notes"
    for p in sorted(ARCHIVE.glob("*.json")):
        key = p.stem.split("-")[0]
        if key not in covered:
            continue
        item = load(p)
        if key in seen or item.get("index_sha", checksum) != checksum:
            raise ValueError("Duplicate accession or different index")
        seen.add(key)
        label, value = classify(item, mapping)
        counts[label] += 1
        if not value:
            continue
        result = item["result"]
        detail = ""
        if label == "Direct screen":
            path = notes / p.name
            if args.notes and not path.exists():
                notes.mkdir(exist_ok=True)
                sleep(1)
                data = fetch(groups[key][item["cik"]], agent, LIMIT)
                store(path, extract(data, item["cik"], result["document"]))
            linked = load(path) if path.exists() else None
            if linked and linked["document"] != result["document"]:
                raise ValueError("Changed footnotes")
            detail = context(linked)
        print(label, key, result["symbol"], value, detail)
    print("Recovered only", dict(counts), "combined coverage", len(covered), "of", len(groups))


if __name__ == "__main__":
    main()
