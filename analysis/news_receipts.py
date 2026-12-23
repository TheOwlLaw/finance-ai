"""Compare read-only headline archives. Never backdate a trading decision."""
from collections import Counter
from contextlib import closing
from datetime import timedelta
from pathlib import Path
import sqlite3
from statistics import median

from finance_ai.config import Settings
from finance_ai.official_statements import classify, purchase
from finance_ai.timeutils import parse_timestamp


def compare(news, main):
    starts = {}
    for kind, completed in news.execute("SELECT kind,completed FROM polls WHERE status='ok' ORDER BY id"):
        starts.setdefault(kind, parse_timestamp(completed))
    first = {}
    for url, title, published, received in main.execute("""
        SELECT e.canonical_url,v.title,v.published_at,v.retrieved_at
        FROM events e JOIN event_versions v ON e.id=v.event_id
        WHERE e.provider IN ('Market-Moving Statements','Breaking World News')
        AND v.authority='secondary_news' AND v.version=1 ORDER BY v.retrieved_at,v.id"""):
        first.setdefault(url, (title, parse_timestamp(published), parse_timestamp(received)))
    counts, leads, seen = Counter(), [], set()
    preexisting = 0
    for kind, url, title, stamp, source, origin, category in news.execute("""
        SELECT kind,url,title,received,source_time,time_basis,timing
        FROM timing_review ORDER BY received, poll_id, kind"""):
        if url in seen:
            counts["repeat_url"] += 1
            continue
        seen.add(url)
        observed, published = parse_timestamp(stamp), parse_timestamp(source)
        if origin == "rss_date" and published and starts.get(kind) and published <= starts[kind]:
            preexisting += 1
        local = first.get(url)
        if not local:
            counts["unmatched"] += 1
        elif local[0] != title:
            counts["changed_title"] += 1
        elif origin != "rss_date" or not published or not observed or not local[2] or not starts.get(kind):
            counts["unverified_time"] += 1
        elif local[1] != published:
            counts["changed_date"] += 1
        elif published > min(local[2], observed):
            counts["invalid_sequence"] += 1
        elif category == "baseline" or published <= starts[kind]:
            counts["baseline_or_preexisting"] += 1
        else:
            counts["comparable"] += 1
            leads.append((local[2] - observed).total_seconds()/60)
            if purchase(title) or classify(title):
                counts["matched_language"] += 1
                deadline = published + timedelta(hours=6)
                if observed <= deadline < local[2]:
                    counts["collector_only_timely"] += 1
                if local[2] <= deadline < observed:
                    counts["main_only_timely"] += 1
    return dict(counts=dict(counts), preexisting_rss=preexisting,
                median_lead_minutes=round(median(leads), 2) if leads else None)


def audit(archive, ledger):
    def read(path):
        return closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro", uri=True))
    with read(archive) as news, read(ledger) as main:
        news.execute("BEGIN")
        main.execute("BEGIN")
        return compare(news, main)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(audit(args.archive, Settings.from_env().database_path))
