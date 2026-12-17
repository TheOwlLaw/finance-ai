"""Audit collection coverage around paper entry without inferring execution."""
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
import sqlite3
from zoneinfo import ZoneInfo

EXCHANGE = ZoneInfo('America/New_York')


def window(db, day):
    start = datetime.combine(day, time(9, 35), EXCHANGE).astimezone(timezone.utc)
    end = start + timedelta(minutes=10)
    a, b = start.isoformat(), end.isoformat()
    prior = db.execute('SELECT max(completed_at) FROM ingestion_runs WHERE completed_at<?',
                       (a,)).fetchone()[0]
    after = db.execute('SELECT min(started_at) FROM ingestion_runs WHERE started_at>=?',
                       (b,)).fetchone()[0]
    counts = db.execute("""SELECT count(*), count(DISTINCT CASE WHEN status='ok'
        AND completed_at<? THEN provider END) FROM ingestion_runs
        WHERE started_at>=? AND started_at<?""", (b,a,b)).fetchone()
    return dict(day=str(day), starts=counts[0], successful_providers=counts[1],
                prior_completion_utc=prior, next_start_utc=after)


if __name__ == '__main__':
    import sys
    path = Path('data/rapid_events.sqlite3').resolve()
    db = sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)
    for arg in sys.argv[1:]:
        print(window(db, date.fromisoformat(arg)))
    print('Execution control', db.execute('SELECT frozen, reason FROM execution_control').fetchone())
