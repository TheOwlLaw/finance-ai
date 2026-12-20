"""Supplemental news review. Keep the forward attention study isolated."""
from contextlib import closing
import re
import sqlite3
import time
from datetime import datetime, timezone

from .official_review import fetch, NAMES
from .official_watch import ROOT, record

DB = ROOT / "purchase-context.sqlite3"
QUERY = '"Trump" ("bought stock" OR "buys stock" OR "stock purchases" OR "bought stakes" OR "bought millions") when:30d'
BUYER = r"^(?:President )?(?:Donald )?Trump"
COMPANY = "(?:" + "|".join(map(re.escape, NAMES)) + ")"
CLAIM = re.compile(BUYER + r"(?:['\u2019]s " + COMPANY +
                   r" (?:stock|share) purchases?\b| (?:has )?(?:bought|buys|purchased|purchases) "
                   r"(?:stock in |shares in |stakes? in )?" + COMPANY + r"\b)", re.I)


def classify(title):
    headline = " ".join(title.split()).rsplit(" - ", 1)[0]
    if "?" in headline or not CLAIM.match(headline):
        return None
    names = [n for n in NAMES if re.search(r"\b" + re.escape(n) + r"\b", headline, re.I)]
    return dict(category="Unverified purchase coverage", mentions=names)


def scan():
    report = fetch(QUERY, classify)
    ROOT.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB)) as db:
        record(db, report)
    return report["scanned"], len(report["review"])


if __name__ == "__main__":
    while True:
        try:
            result = scan()
        except Exception as error:
            result = type(error).__name__
        print(datetime.now(timezone.utc).isoformat(), result, flush=True)
        time.sleep(900)
