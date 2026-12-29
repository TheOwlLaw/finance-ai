"""Read-only polling evidence for the late political purchase study."""
from contextlib import closing
from datetime import timedelta
from pathlib import Path
import sqlite3

from analysis.late_purchases import START, schedule
from finance_ai.timeutils import parse_timestamp, utc_now

HOUR = timedelta(hours=1)


def activity(lower, cutoff, now, runs):
    if lower >= cutoff:
        raise ValueError("Invalid receipt interval")
    if now <= lower:
        return dict(activity="Not started", successful=0, failed=0, nonempty=0,
                    longest_gap_min=None)
    end = min(now, cutoff)
    completed = [(finish, status, count) for start, finish, status, count in runs
                 if lower <= start <= finish <= end and finish > lower]
    ok = sorted(finish for finish, status, _ in completed if status == "ok")
    edges = [lower,*ok,end]
    longest = max(b-a for a,b in zip(edges,edges[1:]))
    if not ok:
        label = "No successful search"
    elif longest > HOUR:
        label = "Search gap over 1 hour"
    elif not any(status == "ok" and count > 0 for _, status, count in completed):
        label = "Successful searches returned no records"
    else:
        label = "No gap over 1 hour"
    return dict(activity=label, successful=len(ok), failed=len(completed)-len(ok),
                nonempty=sum(status == "ok" and count > 0 for _,status,count in completed),
                longest_gap_min=round(longest.total_seconds()/60,1))


def searches(database, start):
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        rows = db.execute("""SELECT started_at,completed_at,status,records_seen FROM ingestion_runs
            WHERE provider='Market-Moving Statements' AND search_kind='purchase'
            AND completed_at IS NOT NULL AND started_at>=?""",(start.isoformat(),))
        return [(parse_timestamp(a),parse_timestamp(b),state,n or 0) for a,b,state,n in rows]


def audit(root, database, rows, now):
    runs = searches(database,START)
    sessions = [(d["date"], c) for d,c in schedule(root) if c > START]
    lower = START + 6*HOUR
    output = []
    for row, (date,cutoff) in zip(rows,sessions,strict=True):
        if row["session"] != date:
            raise ValueError("Mismatched purchase session")
        stats = activity(lower,cutoff,now,runs)
        if row["status"] == "empty":
            label = ("No match observed" if stats["activity"] == "No gap over 1 hour"
                     else "Empty with limited coverage")
        else:
            label = row["status"]
        output.append(dict(session=date,study=label,from_utc=lower.isoformat(),
                           until_utc=cutoff.isoformat(),**stats))
        lower = cutoff
    return output


if __name__ == "__main__":
    from analysis.late_purchases import Settings, report
    root = Path.cwd()
    print(audit(root,Settings.from_env().database_path,report(root),utc_now())[0])
