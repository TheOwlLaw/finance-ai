"""Rolling 24-hour delivery diagnostics for the two mention-study feeds."""
from contextlib import closing
from datetime import timedelta
from pathlib import Path
import sqlite3
from finance_ai.timeutils import parse_timestamp, utc_now

FEEDS = ("Market-Moving Statements", "Breaking World News")
WINDOW = timedelta(minutes=15)


def summarize(records, now):
    start = now-timedelta(days=1)
    rows = []
    for name in FEEDS:
        times = sorted(at for p,status,at in records
                       if p==name and status=="ok" and start-WINDOW<=at<=now)
        failed = sum(p==name and status!="ok" and start<=at<=now
                     for p,status,at in records)
        intervals = [t for t in times if t>=start]
        edges = [start,*intervals,now]
        longest = max((b-a).total_seconds() for a,b in zip(edges,edges[1:]))
        cursor = start
        covered = 0
        for at in times:
            end = min(now,at+WINDOW)
            covered += max(0,(end-max(cursor,at)).total_seconds())
            cursor = max(cursor,end)
        age = (now-times[-1]).total_seconds() if times else None
        rows.append({"Feed":name,"Successful":len(intervals),"Other results":failed,
                     "Minutes since success":round(age/60,1) if times else None,
                     "Longest gap (min)":round(longest/60,1),
                     "Recent success (%)":round(100*covered/86400,2)})
    return rows


def report(database, now):
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        data = db.execute("""SELECT provider,status,completed_at FROM ingestion_runs
            WHERE provider IN (?,?) AND completed_at>=?""",
            (*FEEDS,(now-timedelta(days=1)-WINDOW).date().isoformat())).fetchall()
    return summarize([(p,s,parse_timestamp(t)) for p,s,t in data],now)


if __name__=="__main__":
    from finance_ai.config import Settings
    print(report(Settings.from_env().database_path,utc_now()))
