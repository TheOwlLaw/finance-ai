"""Compare independent minute polling with the original ticker-news archive."""
from contextlib import closing
from datetime import timedelta
from pathlib import Path
import sqlite3
from statistics import median
import sys
from time import sleep

from finance_ai.config import Settings
from finance_ai.providers.alpaca_data import AlpacaMarketData
from finance_ai.tagged_news import archive_path, collect, digest, watchlist
from finance_ai.timeutils import utc_now, parse_timestamp

START = parse_timestamp("2026-12-29T07:30:00Z")
END = START + timedelta(days=1)
WINDOW = timedelta(minutes=15)
PIN = "c8e617aadbda3d7eb1f95ea27b0a98191825af9390b3119a3af239b33241ec42"
BASE = Path("research_runs/tagged-minute-v1/independent")


def capture(root, market):
    names = watchlist(root)
    if digest(sorted(names)) != PIN:
        raise ValueError("Watchlist changed")
    base = root/BASE
    base.parent.mkdir(parents=True,exist_ok=True)
    start = utc_now()
    if not START <= start < END:
        return "outside"
    slot = int((start-START).total_seconds()//60)
    with closing(sqlite3.connect(archive_path(base))) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS attempts(slot INTEGER PRIMARY KEY,status TEXT)")
        if not db.execute("INSERT OR IGNORE INTO attempts VALUES (?, 'started')",(slot,)).rowcount:
            return "recorded"
        db.commit()
        try:
            result = collect(market,names,base)
            status = result["status"]
        except Exception as exc:
            status = type(exc).__name__
        db.execute("UPDATE attempts SET status=? WHERE slot=?",(status,slot))
    return status


def receipts(db):
    return {article:(version,parse_timestamp(created),parse_timestamp(observed))
            for article,version,created,observed in db.execute("""
                SELECT article,version,created,observed FROM stories WHERE rowid IN
                (SELECT min(rowid) FROM stories WHERE article!='' AND article NOT GLOB '*[^0-9]*'
                 GROUP BY article)""")}


def compare(fast, main, now):
    counts = dict(both=0,minute_only=0,trader_only=0,neither=0,pending=0,conflict=0)
    leads = []
    for article in fast.keys() | main.keys():
        a,b = (r if r and (not r[2] or r[2]<=END) else None
               for r in (fast.get(article),main.get(article)))
        if not a and not b:
            continue
        created = (a or b)[1]
        if not any(r and r[1] and START <= r[1] <= END-WINDOW for r in (a,b)):
            continue
        if (a and b and a[:2]!=b[:2]) or any(
                r and (not r[2] or r[2]<created or r[2]>now) for r in (a,b)):
            counts["conflict"] += 1
            continue
        deadline = created+WINDOW
        if deadline > now:
            counts["pending"] += 1
            continue
        x,y = (bool(r and r[2]<=deadline) for r in (a,b))
        counts["both" if x and y else "minute_only" if x else "trader_only" if y else "neither"] += 1
        if x and y:
            leads.append((b[2]-a[2]).total_seconds())
    return dict(**counts,median_lead_seconds=median(leads) if leads else None)


def audit(root,database,now):
    def connect(path):
        return closing(sqlite3.connect(archive_path(path).resolve().as_uri()+"?mode=ro",uri=True))
    closed = int(max(0,(min(now,END)-START).total_seconds())//60)
    with connect(root/BASE) as db, connect(database) as trader:
        statuses = [r[0] for r in db.execute("SELECT status FROM attempts WHERE slot<?",(closed,))]
        return dict(closed=closed,ok=statuses.count("ok"),missing=closed-len(statuses),
                    **compare(receipts(db),receipts(trader),now))


if __name__ == "__main__":
    settings = Settings.from_env()
    if "--watch" in sys.argv:
        market = AlpacaMarketData(settings.alpaca_api_key,settings.alpaca_secret_key,timeout=5)
        while utc_now()<END:
            now = utc_now()
            if now>=START:
                try:
                    print(now,capture(Path.cwd(),market),flush=True)
                except Exception as exc:
                    print(now,type(exc).__name__,flush=True)
            sleep(max(1,60-now.second-now.microsecond/1e6-(utc_now()-now).total_seconds()))
    print(audit(Path.cwd(),settings.database_path,utc_now()))
