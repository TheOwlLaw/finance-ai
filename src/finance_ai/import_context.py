"""First local observation of the monthly BLS import-price reading."""
from contextlib import closing
from datetime import datetime
from pathlib import Path
import re
import sqlite3

from .timeutils import parse_timestamp

MONTHLY = re.compile(
    r'<span\b[^>]*title="All imports, 1-month percent change, not seasonally adjusted"[^>]*>'
    r'\s*([+-]?\d+\.\d+)%\s+in\s+([A-Za-z]{3} \d{4})\s*</span>',re.I)


def import_context(database, now):
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+'?mode=ro',uri=True)) as db:
        rows = db.execute("""SELECT v.summary,v.retrieved_at,v.published_at
            FROM event_versions v JOIN events e ON e.id=v.event_id
            WHERE e.provider='BLS' AND v.authority='primary_official'
              AND v.summary LIKE '%All imports, 1-month%'
            ORDER BY v.id""")
        first = {}
        for text,stamp,published in rows:
            observed, released = parse_timestamp(stamp), parse_timestamp(published)
            if not (observed and released and released <= observed <= now):
                continue
            matches = MONTHLY.findall(text)
            if len(matches)!=1:
                continue
            value, label = matches[0]
            try:
                month = datetime.strptime(label,'%b %Y').date()
            except ValueError:
                continue
            if month >= released.date().replace(day=1):
                continue
            first.setdefault(month,dict(month=label,change=float(value),observed=stamp))
        return first[max(first)] if first else None
