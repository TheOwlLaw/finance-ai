"""Twenty-session matched news study. Read-only with respect to the paper account."""
from pathlib import Path
from statistics import mean
from time import sleep
from analysis.news_remaining import decide, n
from analysis.tagged_minute import capture, archive_path

PIN = "38e5dca7aefac091136a31c2895f494670aefdef7765313b04bf1a3b0df161dd"
BASE = n.ROOT/"forward"
STOP = n.parse_timestamp("2027-02-01T00:00Z")


def calendar(root):
    days = n.load(root/n.ROOT/"calendar.json")["days"]
    if n.digest(days)!=PIN:
        raise ValueError("Changed calendar")
    return days


def session(root, database, day, now, sources=None):
    opening, close = (n.stamp(day,k) for k in ("open","close"))
    if now<opening:
        return [],0
    date = day["date"]
    folder = BASE/date/"collector"
    path = archive_path(root/folder)
    if not path.exists():
        return [],0
    with n.closing(n.sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        polls = db.execute("SELECT count(*) FROM attempts WHERE status='ok'").fetchone()[0]
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='stories'").fetchone():
            return [],polls
    pairs = n.selection(root,database,opening=opening,closing_time=close,folder=folder)
    rows = []
    for s,pair in pairs.items():
        try:
            row = decide(root/BASE/date,s,pair,now,sources,begin=opening,finish=close,study_gaps=True)
        except (OSError,ValueError,TypeError,KeyError,ArithmeticError) as exc:
            row = {"Ticker":s,"Status":"Unverified "+type(exc).__name__}
        if row:
            rows.append({"Session":date,**row})
    return rows,polls


def summary(rows):
    by_day = {}
    for r in rows:
        if r["Status"]=="Measured":
            by_day.setdefault(r["Session"],[]).append(r["Pick net vs SPY (pp)"])
    return mean(mean(v) for v in by_day.values()) if by_day else None


def run(root, database, sources=None):
    now = n.utc_now()
    rows,coverage = [],[]
    for day in calendar(root):
        opening, close = (n.stamp(day,k) for k in ("open","close"))
        if now<opening:
            break
        if sources and opening<=now<close:
            capture(root,sources[1],begin=opening,finish=close,folder=BASE/day["date"]/"collector")
        calls,count = session(root,database,day,now,sources)
        rows.extend(calls)
        coverage.append({"Session":day["date"],"Successful polls":count,
                         "Elapsed minutes":int((min(close,now)-opening)/n.MIN),"Matches":len(calls)})
    return rows,coverage


if __name__=="__main__":
    import sys
    root = Path.cwd()
    days = calendar(root)
    sources = n.clients()
    database = n.Settings.from_env().database_path
    watch = "--watch" in sys.argv
    while n.utc_now()<STOP:
        now = n.utc_now()
        try:
            rows,coverage = run(root,database,sources)
            print(now,len(coverage),"sessions",len(rows),"matches",summary(rows),flush=True)
        except Exception as exc:
            if not watch:
                raise
            print(now,type(exc).__name__,flush=True)
        if not watch:
            break
        active = any(n.stamp(d,"open")-n.MIN<=now<n.stamp(d,"close")+20*n.MIN for d in days)
        upcoming = [(n.stamp(d,"open")-now).total_seconds() for d in days if n.stamp(d,"open")>now]
        sleep(max(1,60-n.utc_now().second) if active else max(1,min([1800,*upcoming])))
