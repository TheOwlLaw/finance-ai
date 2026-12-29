"""Compare first paired detections with recorded events, without writing to the trader."""
from contextlib import closing
from datetime import timedelta
from hashlib import sha256
import json
import sqlite3

from finance_ai.config import Settings
from finance_ai.timeutils import parse_timestamp, utc_now
from finance_ai.world_news_report import COUNT, LABELS, ROOT, START, STEP, load, summary

FOLLOW = timedelta(minutes=15)
LOOKBACK = timedelta(days=1)


def compare(records, events, now):
    elapsed = min(COUNT, max(0, (now - START) // STEP))
    stats = summary(records, elapsed)
    first = {}
    for record in sorted(records, key=lambda r: r["slot"]):
        if not summary([record], elapsed)["paired"]:
            continue
        end = parse_timestamp(record["end"])
        a, b = (set(record["hits"][label]) for label in LABELS)
        for key in a | b:
            source = "both" if key in a & b else "standard" if key in a else "hour"
            first.setdefault(key, (source, end))

    matches = {}
    for title, stamp in events:
        key = sha256(" ".join(title.casefold().split()).encode()).hexdigest()
        if key not in first:
            continue
        received = parse_timestamp(stamp)
        end = first[key][1]
        if end - LOOKBACK <= received <= min(now, end + FOLLOW):
            matches[key] = min(received, matches.get(key, received))
    groups = {label: dict(already_recorded=0, later_within_15m=0, pending=0,
                          unmatched_after_15m=0) for label in (*LABELS, "both")}
    for key, (source, end) in first.items():
        if key in matches:
            outcome = "already_recorded" if matches[key] <= end else "later_within_15m"
        else:
            outcome = "pending" if now < end + FOLLOW else "unmatched_after_15m"
        groups[source][outcome] += 1
    return dict(valid_pairs=stats["paired"], first_detection=groups)


def audit(root, database, now):
    elapsed = min(COUNT, max(0, (now - START) // STEP))
    records = []
    for slot in range(elapsed):
        path = root / ROOT / f"{slot:03}.json"
        if path.exists():
            record = load(path)
            if record["slot"] != slot:
                raise ValueError("Wrong slot")
            records.append(record)
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        events = db.execute("SELECT title,retrieved_at FROM event_versions WHERE retrieved_at BETWEEN ? AND ?",
                            ((START - LOOKBACK).isoformat(), min(now, START + COUNT*STEP + FOLLOW).isoformat()))
        return compare(records, events, now)


if __name__ == "__main__":
    from pathlib import Path
    print(json.dumps(audit(Path.cwd(), Settings.from_env().database_path, utc_now()), indent=2))
