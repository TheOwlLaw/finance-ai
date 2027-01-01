"""Sector attention only. Headlines do not establish enacted policy or direction."""
from datetime import timedelta
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import re
import sys
from time import sleep

from finance_ai.official_review import fetch, digest
from finance_ai.timeutils import parse_timestamp, utc_now

QUERY = '("chip exports" OR "chip export" OR "semiconductor exports") (Trump OR Congress OR Senate OR Commerce) when:1d'
ROOT = Path("research_runs/chip-sector-v1")


def classify(title):
    headline, sep, source = " ".join(title.split()).rpartition(" - ")
    if not sep or not source or "?" in headline:
        return None
    if not all(re.search(pattern, headline, re.I) for pattern in (
            r"\b(?:chips?|semiconductors?)\s+exports?\b",
            r"\b(?:Trump|Congress|Senate|Commerce Department|White House)\b",
            r"\b(?:bills?|veto\w*|controls?|restric\w*|ban\w*|licens\w*|limits?|curbs?)\b")):
        return None
    return dict(outlet=source.casefold(), normalized=" ".join(re.findall(r"\w+", headline.casefold())))


def screen(report):
    observed = parse_timestamp(report["observed"])
    if report["query"] != QUERY or not observed:
        raise ValueError("Unexpected source")
    titles, outlets = set(), set()
    late = invalid = 0
    for row in report["review"]:
        match = classify(row["title"])
        if not match:
            raise ValueError("Unexpected article")
        try:
            published = parsedate_to_datetime(row["published"])
            if not published.tzinfo or published > observed:
                raise ValueError
        except (TypeError, ValueError, OverflowError):
            invalid += 1
            continue
        if observed-published > timedelta(hours=6):
            late += 1
            continue
        if match["normalized"] in titles:
            continue
        titles.add(match["normalized"])
        outlets.add(match["outlet"])
    return dict(fresh_titles=len(titles), outlets=len(outlets), late=late, invalid=invalid,
                review_soxx=len(outlets) >= 2)


def cycle():
    report = fetch(QUERY, classify)
    report["screen"] = screen(report)
    ROOT.mkdir(parents=True, exist_ok=True)
    with (ROOT/(digest(report)+".json")).open("x", encoding="utf8") as stream:
        json.dump(report, stream)
    print(report["observed"], report["scanned"], report["screen"], flush=True)
    return report


if __name__ == "__main__":
    while True:
        try:
            cycle()
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now().isoformat(), type(exc).__name__, flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(1800)
