"""Research-only export coverage. Count publishers, never infer policy enactment."""
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import re
import sys
from time import sleep

from finance_ai.official_review import fetch, digest

QUERY = '("Nvidia" OR "AMD" OR "Intel") ("export controls" OR "chip exports" OR "export restrictions" OR "export ban") when:1d'
ROOT = Path("research_runs/chip-policy")
COMPANIES = {"NVDA": "Nvidia", "AMD": "AMD", "INTC": "Intel"}


def classify(title):
    headline, sep, outlet = " ".join(title.split()).rpartition(" - ")
    if not sep or not outlet or "?" in headline:
        return None
    if not re.search(r"\bexports?\b", headline, re.I):
        return None
    if not re.search(r"\b(control\w*|restrict\w*|ban|bans|limits?|bill[s]?|licen[sc]\w*|veto\w*)\b", headline, re.I):
        return None
    symbols = [s for s, name in COMPANIES.items()
               if re.search(r"\b" + name + r"\b", headline, re.I)]
    if symbols:
        return dict(symbols=symbols, outlet=outlet.casefold(), headline=headline.casefold())


def screen(report):
    observed = datetime.fromisoformat(report["observed"])
    if not observed.tzinfo or report["query"] != QUERY:
        raise ValueError("Unexpected feed or observation time")
    result = {}
    for symbol in COMPANIES:
        titles, outlets = set(), set()
        for row in sorted(report["review"], key=lambda x: x["url"]):
            if symbol not in row["symbols"]:
                continue
            try:
                published = parsedate_to_datetime(row["published"])
            except (ValueError, TypeError, OverflowError):
                continue
            if not published.tzinfo or not observed-timedelta(hours=6) <= published <= observed:
                continue
            if row["headline"] in titles:
                continue
            titles.add(row["headline"])
            outlets.add(row["outlet"])
        result[symbol] = dict(titles=len(titles), publishers=len(outlets), review=len(outlets)>=2)
    return result


def main():
    report = fetch(QUERY, classify)
    report["screen"] = screen(report)
    ROOT.mkdir(parents=True, exist_ok=True)
    path = ROOT / (digest(report) + ".json")
    with path.open("x", encoding="utf8") as stream:
        json.dump(report, stream, indent=2)
    print(report["observed"], report["scanned"], len(report["review"]), report["screen"])


if __name__ == "__main__":
    if "--watch" in sys.argv:
        while True:
            try:
                main()
            except Exception as error:
                print(type(error).__name__, file=sys.stderr, flush=True)
            sys.stdout.flush()
            sleep(1800)
    else:
        main()
