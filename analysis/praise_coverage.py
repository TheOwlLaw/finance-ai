"""Coverage of publication times by successful targeted endorsement searches."""
from contextlib import closing
from datetime import timedelta
from pathlib import Path
import sqlite3

from analysis.praise_forward import START, STOP
from finance_ai.power_evidence import sleep_minutes
from finance_ai.timeutils import parse_timestamp, utc_now

WINDOW = timedelta(minutes=15)


def coverage(attempts, intervals, start, cutoff, now):
    end = min(now,cutoff)-WINDOW
    if end<=start:
        return None
    cursor = start
    gaps = []
    ok = failed = 0
    for t,status in sorted(attempts):
        if not start<=t<cutoff or t>now:
            continue
        if status!="ok":
            failed += 1
            continue
        ok += 1
        left = min(t-WINDOW,end)
        if left>cursor:
            gaps.append((cursor,left))
        cursor = max(cursor,min(t,end))
    if cursor<end:
        gaps.append((cursor,end))
    missing = sum((b-a).total_seconds() for a,b in gaps)
    total = (end-start).total_seconds()
    return dict(success=ok,other=failed,percent=100*(total-missing)/total,
                missed_minutes=missing/60,
                longest_minutes=max(((b-a).total_seconds()/60 for a,b in gaps),default=0),
                sleep_overlap=None if intervals is None else sum(sleep_minutes(intervals,a,b) for a,b in gaps))


ARCHIVE = Path("research_runs/news-only/headline-timing.sqlite3")


def audit(database,intervals,now,root=None):
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        attempts = [(t,status) for stamp,status in db.execute("""
            SELECT completed_at,status FROM ingestion_runs
            WHERE provider='Market-Moving Statements' AND search_kind='endorsement'
            AND completed_at IS NOT NULL""") if (t:=parse_timestamp(stamp))]
    sources = {"Trader":attempts}
    if root is not None and (root/ARCHIVE).is_file():
        with closing(sqlite3.connect((root/ARCHIVE).resolve().as_uri()+"?mode=ro",uri=True)) as db:
            extra = [(t,status) for stamp,status in db.execute(
                "SELECT completed,status FROM polls WHERE kind='endorsement'")
                if (t:=parse_timestamp(stamp))]
        sources.update({"Independent":extra,"Either":attempts+extra})
    periods = {"Latest full hour":(now-WINDOW-timedelta(hours=1),now+timedelta(microseconds=1)),
               "Past seven days":(now-timedelta(days=7),now+timedelta(microseconds=1)),
               "Study":(START,STOP)}
    return {(period,source):coverage(polls,intervals,start,end,now)
            for period,(start,end) in periods.items() for source,polls in sources.items()}



if __name__=="__main__":
    from finance_ai.config import Settings
    from finance_ai.power_evidence import local_sleep
    now = utc_now()
    print(now,audit(Settings.from_env().database_path,local_sleep(),now,Path.cwd()))
