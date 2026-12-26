"""Supplemental news review. Keep the forward attention study isolated."""
from contextlib import closing
import re
import sqlite3
import time
from datetime import datetime, timezone

from .official_review import fetch, NAMES
from .official_watch import ROOT, record
from .official_statements import EXCLUDE, PERSON, TICKER_MARKER

DB = ROOT / "purchase-context.sqlite3"
QUERY = '"Trump" ("bought stock" OR "buys stock" OR "stock purchases" OR "bought stakes" OR "bought millions") when:30d'
BUYER = r"^(?:President )?(?:Donald )?Trump"
COMPANY = "(?:" + "|".join(map(re.escape, NAMES)) + ")"
PUBLIC_BUYER = re.compile(r"\b(?:government|administration|Pentagon|Treasury|taxpayer|federal|White House|on behalf of)\b", re.I)
CLAIM = re.compile(BUYER + r"(?:['\u2019]s " + COMPANY +
                   r" (?:stock|share) purchases?\b| (?:has )?(?:bought|buys|purchased|purchases) "
                   r"(?:(?:stock|shares?|stakes?) (?:in|of) " + COMPANY +
                   r"\b|" + COMPANY + r" (?:stock|shares?)\b))", re.I)
UNTICKERED = re.compile(
    rf"(?P<speaker>{PERSON}) (?:Buys (?P<issuer>.+?) Stock|Adds To (?P<position>.+?) Position(?: Again)?), "
    r"Buying Up To \$(?P<ceiling>[1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]*)")


def untickered(title):
    """Secondary coverage for manual review only. Never assign a symbol."""
    text = " ".join(title.split())
    if EXCLUDE.search(text) or PUBLIC_BUYER.search(text) or TICKER_MARKER.search(text):
        return None
    match = UNTICKERED.fullmatch(text.rsplit(" - ", 1)[0])
    if not match:
        return None
    amount = match["ceiling"].replace(",", "")
    issuer = match["issuer"] or match["position"]
    if len(amount) > 15 or not re.fullmatch(r"[A-Za-z][A-Za-z0-9 .&'-]{0,90}", issuer):
        return None
    return dict(speaker=match["speaker"], company=issuer, ceiling=int(amount))


def classify(title):
    headline = " ".join(title.split()).rsplit(" - ", 1)[0]
    if EXCLUDE.search(headline) or PUBLIC_BUYER.search(headline) or not CLAIM.match(headline):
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
