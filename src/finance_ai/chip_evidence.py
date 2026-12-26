"""Find first local White House references to the 119th Congress chip bill."""
from contextlib import closing
import re
import sqlite3
from urllib.parse import urlsplit

from .timeutils import parse_timestamp


def references(database):
    found = {}
    with closing(sqlite3.connect(database.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        for url, title, body, published, seen in db.execute("""
            SELECT e.canonical_url,v.title,v.summary,v.published_at,v.retrieved_at
            FROM events e JOIN event_versions v ON e.id=v.event_id
            WHERE e.provider='White House'"""):
            parsed = urlsplit(url)
            if parsed.scheme != "https" or parsed.netloc != "www.whitehouse.gov":
                continue
            pub, receipt = parse_timestamp(published), parse_timestamp(seen)
            if not pub or not receipt or pub > receipt or not "2026-12-20" <= pub.date().isoformat() <= "2027-01-03":
                continue
            if not re.search(r"\b(?:S\.?\s*6088|Export Controls Modernization Act(?: of 2026)?)\b",
                             (title or "")+" "+(body or ""), re.I):
                continue
            if url not in found or receipt < found[url]:
                found[url] = receipt
    return sorted((time.isoformat(), url) for url,time in found.items())
