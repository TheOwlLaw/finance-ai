from contextlib import closing
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
import json
import sqlite3

from .official_watch import DB


def audit(path=DB):
    """Measure observed delays without attributing gaps to the publisher."""
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('BEGIN')
        polls = [datetime.fromisoformat(row[0]) for row in
                 db.execute('SELECT observed FROM polls ORDER BY observed')]
        gaps = [b - a for a, b in zip(polls, polls[1:])]
        previous = dict(zip(polls[1:], polls))
        counts = dict(invalid=0, initial=0, after_gap=0, continuous=0)
        delays = []
        for stamp, raw in db.execute('SELECT first_seen, original FROM stories'):
            seen = datetime.fromisoformat(stamp)
            try:
                published = parsedate_to_datetime(json.loads(raw).get('published'))
                delay = seen - published
                if delay < timedelta() or seen not in polls:
                    raise ValueError
            except (ValueError, TypeError, OverflowError, AttributeError):
                counts['invalid'] += 1
                continue
            delays.append(delay)
            if seen not in previous:
                counts['initial'] += 1
            elif seen - previous[seen] > timedelta(minutes=20):
                counts['after_gap'] += 1
            else:
                counts['continuous'] += 1
    return dict(polls=len(polls), longest_gap_minutes=round(max(gaps, default=timedelta()).total_seconds()/60, 1),
                first_seen=counts, within_six_hours=sum(d <= timedelta(hours=6) for d in delays),
                youngest_hours=round(min(delays).total_seconds()/3600, 2) if delays else None)


if __name__ == '__main__':
    print(json.dumps(audit(), indent=2))
