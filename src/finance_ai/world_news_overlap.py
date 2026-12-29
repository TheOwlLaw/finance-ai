"""Compare first paired detections with recorded events, without writing to the trader."""
from contextlib import closing
from datetime import timedelta
from hashlib import sha256
import sqlite3

from finance_ai.timeutils import parse_timestamp
from finance_ai.world_news_report import COUNT, LABELS, ROOT, START, STEP, load, summary

FOLLOW = timedelta(minutes=15)
LOOKBACK = timedelta(days=1)


def coverage(end, polls, now):
    # Count only nonempty successful searches wholly inside the follow-up.
    # Assign each poll once by completion, even if it crosses a bin boundary.
    bins = [0, 0, 0]
    for start, finish in polls:
        if end <= start <= finish <= min(end + FOLLOW, now):
            bins[min(2, (finish - end) // (FOLLOW / 3))] += 1
    return bins


def compare(records, events, now, polls=()):
    elapsed = min(COUNT, max(0, (now - START) // STEP))
    stats = summary(records, elapsed)
    first = {}
    windows = {}
    for record in sorted(records, key=lambda r: r["slot"]):
        if not summary([record], elapsed)["paired"]:
            continue
        end = parse_timestamp(record["end"])
        windows[end] = coverage(end, polls, now)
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
    covered = dict.fromkeys(groups, 0)
    for key, (source, end) in first.items():
        if key in matches:
            outcome = "already_recorded" if matches[key] <= end else "later_within_15m"
        else:
            outcome = "pending" if now < end + FOLLOW else "unmatched_after_15m"
        groups[source][outcome] += 1
        if outcome == "unmatched_after_15m" and all(windows[end]):
            covered[source] += 1
    return dict(valid_pairs=stats["paired"], first_detection=groups,
                completed_windows=sum(end + FOLLOW <= now for end in windows),
                fully_polled_windows=sum(end + FOLLOW <= now and all(bins)
                                         for end, bins in windows.items()),
                unmatched_with_full_polling=covered,
                latest_poll_counts_5m=windows[max(windows)] if windows else None)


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
        rows = db.execute("""SELECT started_at, completed_at FROM ingestion_runs
                             WHERE provider='Breaking World News' AND status='ok'
                             AND records_seen > 0 AND completed_at IS NOT NULL
                             AND started_at BETWEEN ? AND ?""",
                          (START.isoformat(), min(now, START + COUNT*STEP + FOLLOW).isoformat()))
        polls = [(parse_timestamp(start), parse_timestamp(end)) for start, end in rows]
        return compare(records, events, now, polls)
