"""Attribute tagged headline delays to observed polling coverage, read-only."""
from bisect import bisect_left, bisect_right
from collections import Counter
from contextlib import closing
from datetime import timedelta
from pathlib import Path
import sqlite3

from finance_ai.config import Settings
from finance_ai.news_latency import polls
from finance_ai.tagged_news import archive_path
from finance_ai.timeutils import parse_timestamp, utc_now


def classify(created, received, times, minutes):
    if not created or not received or received<created:
        return "invalid"
    deadline = created+timedelta(minutes=minutes)
    if received<=deadline:
        return "timely"
    if not times or deadline<times[0]:
        return "before_logs"
    if bisect_right(times,deadline)==bisect_left(times,created):
        return "no_poll"
    step = (deadline-created)/3
    edges = [created,created+step,created+2*step]
    indices = [bisect_left(times,t) for t in edges]+[bisect_right(times,deadline)]
    return "full" if all(b>a for a,b in zip(indices,indices[1:])) else "partial"


def audit(root, database, now):
    times = sorted(t for t in polls(root, nonempty=True) if t <= now)
    uri = archive_path(database).resolve().as_uri()+"?mode=ro"
    with closing(sqlite3.connect(uri,uri=True)) as db:
        rows = [(parse_timestamp(c),parse_timestamp(r)) for c,r in db.execute(
            "SELECT created,observed FROM stories WHERE rowid IN (SELECT MIN(rowid) FROM stories WHERE article!='' AND article NOT GLOB '*[^0-9]*' GROUP BY article)")]
    if not times:
        raise ValueError("No usable tagged news logs")
    result = {n:dict(Counter(classify(c,r,times,n) for c,r in rows)) for n in (15,360)}
    return dict(first=times[0],last=times[-1],polls=len(times),articles=len(rows),windows=result)


if __name__ == "__main__":
    print(audit(Path.cwd(),Settings.from_env().database_path,utc_now()))
