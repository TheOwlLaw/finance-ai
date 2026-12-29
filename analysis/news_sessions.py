"""Compare archived stories to logged collection opportunities, without orders."""
from bisect import bisect_left
from contextlib import closing
from datetime import timedelta
from pathlib import Path
import sqlite3

from analysis.tagged_polling import Settings, archive_path, polls, parse_timestamp
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import stamp

MIN = timedelta(minutes=1)


def session(start, end, responses, stories):
    times = sorted(t for t in responses if start <= t < end)
    slots = int((end-start)/MIN)
    if slots <= 0:
        raise ValueError("Invalid session")
    covered = 0
    for i in range(slots):
        t = start+i*MIN
        idx = bisect_left(times,t)
        if idx < len(times) and times[idx] <= t+15*MIN:
            covered += 1
    events = [(c,r) for c,r in stories if start <= c < end]
    if any(r<c for c,r in events):
        raise ValueError("Receipt predates publication")
    return dict(polls=len(times),minutes=slots,covered=covered,articles=len(events),
                timely=sum(r<end and r<=c+15*MIN for c,r in events),
                after_close=sum(r>=end for c,r in events))


def main():
    times = polls(Path.cwd(),nonempty=True)
    path = archive_path(Settings.from_env().database_path)
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        stories = [(parse_timestamp(c),parse_timestamp(r)) for c,r in db.execute("""
            SELECT created,observed FROM stories WHERE rowid IN (
            SELECT min(rowid) FROM stories WHERE article!=''
            AND article NOT GLOB '*[^0-9]*' GROUP BY article)""")]
    broker,_ = clients()
    for day in broker.calendar("2026-12-16","2026-12-28"):
        print(day["date"],session(stamp(day,"open"),stamp(day,"close"),times,stories))


if __name__ == "__main__":
    main()
