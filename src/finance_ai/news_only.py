"""Isolated public headline timing archive. No execution or ledger imports."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import time

from .providers.news import GdeltNewsAdapter, StatementNewsAdapter
from .timeutils import utc_now

QUERIES = {"purchase": StatementNewsAdapter.purchases, "endorsement": StatementNewsAdapter.targeted}


def check_environment(env):
    if any(key.upper().startswith(("ALPACA_", "APCA_")) for key in env):
        raise RuntimeError("Use a separate environment without broker credentials")


def initialize(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS polls(
            id INTEGER PRIMARY KEY, kind TEXT, started TEXT, completed TEXT,
            status TEXT, records INTEGER, added INTEGER);
        CREATE TABLE IF NOT EXISTS headlines(
            kind TEXT, url TEXT, title TEXT, received TEXT, source_time TEXT,
            time_basis TEXT, poll_id INTEGER REFERENCES polls(id), PRIMARY KEY(kind,url));
        CREATE VIEW IF NOT EXISTS timing_review AS
            SELECT h.*, CASE
                WHEN h.poll_id = (SELECT min(p.id) FROM polls p WHERE p.kind=h.kind AND p.status='ok')
                    THEN 'baseline'
                WHEN h.time_basis!='rss_date' THEN 'index_time'
                WHEN julianday(h.source_time) IS NULL OR julianday(h.received) IS NULL
                     OR julianday(h.source_time)>julianday(h.received) THEN 'unknown'
                WHEN julianday(h.received)>julianday(h.source_time)+0.25 THEN 'late'
                ELSE 'within_six_hours' END AS timing
            FROM headlines h;
    """)


def poll(db, kind, adapter):
    start = utc_now()
    started = start.isoformat()
    try:
        records = adapter.fetch()
    except Exception as exc:
        with db:
            db.execute("INSERT INTO polls VALUES(NULL,?,?,?,?,0,0)",
                       (kind, started, utc_now().isoformat(), type(exc).__name__))
        return type(exc).__name__, 0
    finish = utc_now()
    if (not 0 <= (finish - start).total_seconds() < 600 or
            any(not start <= r.retrieved_at <= finish for r in records)):
        with db:
            db.execute("INSERT INTO polls VALUES(NULL,?,?,?,?,?,0)",
                       (kind, started, finish.isoformat(), "interrupted", len(records)))
        return "interrupted", 0
    with db:
        cursor = db.execute("INSERT INTO polls VALUES(NULL,?,?,?,?,?,0)",
                            (kind, started, finish.isoformat(), "ok", len(records)))
        added = 0
        for record in records:
            if not record.canonical_url.startswith("https://") or not record.title.strip():
                continue
            rss = record.source_metadata.get("transport") == "google_news_rss_fallback"
            stamp = record.published_at
            row = (kind, record.canonical_url, record.title, record.retrieved_at.isoformat(),
                   stamp.isoformat() if stamp else None, "rss_date" if rss else "gdelt_seen", cursor.lastrowid)
            added += db.execute("INSERT OR IGNORE INTO headlines VALUES(?,?,?,?,?,?,?)", row).rowcount
        db.execute("UPDATE polls SET added=? WHERE id=?", (added, cursor.lastrowid))
    return "ok", added


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    check_environment(os.environ)
    args.directory.mkdir(parents=True, exist_ok=True)
    cooldowns = {}
    sources = {k: GdeltNewsAdapter("Market-Moving Statements", query, "FinanceAI-NewsReview/1.0", cooldowns)
               for k, query in QUERIES.items()}
    with closing(sqlite3.connect(args.directory / "headline-timing.sqlite3")) as db:
        initialize(db)
        while True:
            for kind, source in sources.items():
                status, count = poll(db, kind, source)
                # Detached watches can lose stdout when the launching shell exits.
                # Each attempt is already logged in the polls table.
                if not args.watch:
                    print(utc_now().isoformat(), kind, status, count, flush=True)
                if args.watch or kind == "purchase":
                    time.sleep(150 if args.watch else 6)
            if not args.watch:
                break


if __name__ == "__main__":
    main()
