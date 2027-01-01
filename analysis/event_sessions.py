"""Separate regular-session assessment blockers from overnight intake."""
from collections import Counter
from contextlib import closing
import sqlite3

from finance_ai.config import Settings
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import NY
from finance_ai.timeutils import parse_timestamp


def classify(calendar, instant):
    day = calendar.get(instant.astimezone(NY).date().isoformat())
    return bool(day and stamp(day, "open") <= instant < stamp(day, "close"))


def summarize(rows, calendar):
    counts = Counter()
    unique = set()
    for event, seen, assessed, stage, label in rows:
        inside = classify(calendar, parse_timestamp(assessed))
        counts["assessed", inside] += 1
        counts[stage, inside] += 1
        counts["directional", inside] += int(label != "NO_ACTION")
        counts["received in session", inside] += int(classify(calendar, parse_timestamp(seen)))
        unique.add((event, inside))
    for _, inside in unique:
        counts["unique events", inside] += 1
    return counts


def main():
    uri = Settings.from_env().database_path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        rows = db.execute("""SELECT t.event_id, e.first_retrieved_at, t.created_at,
            d.rejection_stage, t.label FROM research_theses t
            JOIN events e ON e.id=t.event_id
            JOIN decision_traces d ON d.thesis_id=t.id AND d.event_id=t.event_id
            WHERE t.horizon_seconds=3600""").fetchall()
    if not rows:
        raise ValueError("No traced hourly assessments")
    dates = [parse_timestamp(t).astimezone(NY).date().isoformat()
             for row in rows for t in row[1:3]]
    broker, _ = clients()
    calendar = {d["date"]: d for d in broker.calendar(min(dates), max(dates))}
    if not calendar:
        raise ValueError("No exchange calendar")
    counts = summarize(rows, calendar)
    print(min(dates), max(dates), "regular / outside")
    for key in sorted({k for k, _ in counts}, key=str):
        print(key, counts[key, True], counts[key, False])


if __name__ == "__main__":
    main()
