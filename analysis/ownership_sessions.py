"""Compare a two-session lag with the existing calendar rule. No orders."""
from collections import defaultdict
from datetime import date, timedelta
import json
from pathlib import Path
import sys
from time import sleep

from analysis.form4_recover import ARCHIVE, ROOT, LIMIT, Settings, daily_index, fetch, verified, load, store
from analysis.filing_overlap import reports
from finance_ai.form4_forward import clients
from finance_ai.form4_intake import direct_value, screen
from finance_ai.form4_notes import context, extract
from finance_ai.strategy_experiment import NY
from finance_ai.timeutils import parse_timestamp


def compare(result, publication, sessions):
    day = parse_timestamp(publication).astimezone(NY).date()
    prior = [d for d in sessions if d <= day]
    if len(prior) < 3 or prior[-1] != day or prior != sorted(set(prior)):
        raise ValueError("Need three ordered sessions ending on filing day")
    eligible = set(prior[-3:])
    return screen(result, publication), direct_value(result, lambda d: d in eligible)


def review_notes(linked):
    text = " ".join(linked["linked"]).casefold()
    if "dividend reinvestment" in text or "employee stock purchase acquisition" in text:
        return "Plan acquisition mentioned"
    if "translated from" in text:
        return "Check currency and share class"
    return context(linked)


def main(day):
    agent = Settings.from_env().user_agent
    groups, _ = daily_index(day, agent)
    covered = verified(groups)
    broker, _ = clients()
    calendar = broker.calendar((day-timedelta(days=14)).isoformat(), day.isoformat())
    sessions = [date.fromisoformat(d["date"]) for d in calendar]
    mapping = defaultdict(set)
    for row in json.loads(Path("data/ownership_tickers.json").read_bytes()).values():
        mapping[row["ticker"]].add(int(row["cik_str"]))
    notes = ARCHIVE / "notes"
    notes.mkdir(exist_ok=True)
    print("Coverage", len(covered), len(groups), sessions[-3:])
    for key, cik, result in reports(groups, covered):
        live = ROOT / (key+".json")
        name = f"{key}-{cik}.json"
        stamp = load(live)["published"] if live.exists() else load(ARCHIVE/name)["accepted"]
        if not result["purchases"]:
            continue
        old, new = compare(result, stamp, sessions)
        if old == new:
            continue
        symbol = result["symbol"]
        if mapping[symbol] != {cik}:
            print(key, symbol, "unverified ticker")
            continue
        path = notes/name
        if not path.exists():
            sleep(1)
            raw = fetch(groups[key][cik], agent, LIMIT)
            store(path, extract(raw, cik, result["document"]))
        linked = load(path)
        if linked["document"] != result["document"]:
            raise ValueError("Changed document")
        print(key, symbol, old, new, review_notes(linked), flush=True)


if __name__ == "__main__":
    main(date.fromisoformat(sys.argv[1]))
