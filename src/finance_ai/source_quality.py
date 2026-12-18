"""Read-only timing audit of first-captured events; no broker access."""
from __future__ import annotations

from contextlib import closing
from datetime import timedelta
import json
from pathlib import Path
import sqlite3
import statistics

from .config import Settings
from .timeutils import parse_timestamp, utc_now


def summarize(rows, freshness_seconds=900):
    providers = {}
    for row in rows:
        item = providers.setdefault(row['provider'], {'events': 0, 'missing_source_time': 0,
            'future_source_time': 0, 'within_window': 0, 'late': 0, '_latencies': []})
        item['events'] += 1
        retrieved = parse_timestamp(row['retrieved_at'])
        published = parse_timestamp(row['published_at']) or parse_timestamp(row['provider_time'])
        if retrieved is None or published is None:
            item['missing_source_time'] += 1
            continue
        latency = (retrieved - published).total_seconds()
        if latency < -5:
            item['future_source_time'] += 1
            continue
        latency = max(0, latency)
        item['_latencies'].append(latency)
        item['within_window' if latency <= freshness_seconds else 'late'] += 1
    for item in providers.values():
        latencies = item.pop('_latencies')
        item['median_detection_seconds'] = statistics.median(latencies) if latencies else None
        item['within_window_fraction_all_events'] = item['within_window'] / item['events']
    return providers


def audit(path: Path, now=None, lookback_hours=48):
    current = now or utc_now()
    start = current - timedelta(hours=lookback_hours)
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute('''SELECT e.provider,v.published_at,v.provider_time,v.retrieved_at
            FROM event_versions v JOIN events e ON e.id=v.event_id WHERE v.version=1
            AND julianday(v.retrieved_at)>=julianday(?) AND julianday(v.retrieved_at)<=julianday(?)''',
            (start.isoformat(), current.isoformat())).fetchall()
    return {'as_of': current.isoformat(), 'capture_window_hours': lookback_hours,
            'freshness_window_seconds': 900, 'first_capture_events': len(rows),
            'providers': summarize(rows),
            'interpretation': 'First captures only; source timestamps are reported, not independently certified. Timing coverage is not predictive accuracy or return evidence.'}


if __name__ == '__main__':
    print(json.dumps(audit(Settings.from_env(Path.cwd()).database_path), indent=2))
