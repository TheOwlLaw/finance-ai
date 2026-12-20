"""Measure delays before trial checks without reading account or order output."""
from collections import defaultdict
from datetime import datetime
import json
import sqlite3
from contextlib import closing
from finance_ai.config import Settings
from math import ceil
from pathlib import Path
from statistics import median


def measure(lines):
    completed, current, checks = [], [], []
    abandoned = 0
    for line in lines:
        try:
            item = json.loads(line)
            stage = item["runtime_stage"]
            stamp = datetime.fromisoformat(item["observed_at"])
            if stamp.utcoffset() is None:
                continue
        except (TypeError, ValueError, KeyError):
            continue
        if stage == "ingestion":
            abandoned += bool(current)
            current = [(stage, stamp)]
        elif current:
            if stamp < current[-1][1] or stage == "cycle_complete":
                abandoned += 1
                current = []
                continue
            current.append((stage, stamp))
            if stage == "prospective_trial":
                parts = defaultdict(float)
                for (label, start), (_, end) in zip(current, current[1:]):
                    parts[label] += (end-start).total_seconds()
                completed.append(dict(parts))
                checks.append(stamp)
                current = []
    return completed, checks, abandoned, bool(current)


def describe(values):
    ordered = sorted(values)
    if not ordered:
        return None
    return [round(v, 2) for v in (median(ordered), ordered[ceil(.95*len(ordered))-1], ordered[-1])]


def providers(db, start):
    groups = defaultdict(list)
    for name, begin, finish in db.execute(
            "SELECT provider,started_at,completed_at FROM ingestion_runs "
            "WHERE started_at>=? AND completed_at IS NOT NULL", (start.isoformat(),)):
        elapsed = (datetime.fromisoformat(finish)-datetime.fromisoformat(begin)).total_seconds()
        if elapsed >= 0:
            groups[name].append(elapsed)
    return sorted(groups.items(), key=lambda pair: sum(pair[1]), reverse=True)


def main():
    record = json.loads(Path("logs/goal-paper-session.json").read_text(encoding="utf-8-sig"))
    with Path(record["stderr"]).open(encoding="utf-8-sig", errors="replace") as stream:
        rows, checks, abandoned, pending = measure(stream)
    gaps = [(b-a).total_seconds() for a,b in zip(checks, checks[1:])]
    print("Checks, interrupted, pending", len(rows), abandoned, pending)
    print("Median, p95, max seconds")
    print("Between checks", describe(gaps), "gaps >=600s", sum(v >= 600 for v in gaps))
    print("Before check", describe([sum(r.values()) for r in rows]))
    for stage in sorted({s for r in rows for s in r}):
        print(stage, describe([r[stage] for r in rows if stage in r]))


    uri = Settings.from_env().database_path.resolve().as_uri()+"?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        start = datetime.fromisoformat(record["started_at_utc"].replace("Z", "+00:00"))
        print("Top providers by cumulative recorded seconds since launch, all writers")
        for name, intervals in providers(db, start)[:6]:
            print(name, len(intervals), round(sum(intervals), 2), describe(intervals))


if __name__ == "__main__":
    main()
