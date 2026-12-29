"""Log first-seen broad-feed mentions for later evaluation without placing orders."""
from contextlib import closing
from datetime import timedelta
from pathlib import Path
import sqlite3
from time import sleep

from analysis.headline_tags import scan, Settings, AlpacaMarketData, watchlist, parse_timestamp
from finance_ai.timeutils import utc_now

END = parse_timestamp("2026-12-29T21:00:00Z")
FILE = Path("research_runs/headline-tags-v1/mentions.sqlite3")


def record(db, rows, names, now):
    db.execute("""CREATE TABLE IF NOT EXISTS first_seen(
        id TEXT PRIMARY KEY, received TEXT, created TEXT, updated TEXT, timely INTEGER)""")
    db.execute("""CREATE TABLE IF NOT EXISTS mentions(
        id TEXT, symbol TEXT, category TEXT, PRIMARY KEY(id,symbol))""")
    db.execute("""CREATE TABLE IF NOT EXISTS checks(received TEXT PRIMARY KEY, stories INTEGER,
        overlap INTEGER)""")
    overlap = 0
    for row in rows:
        article = str(row["id"])
        if not article.isdecimal():
            continue
        created, updated = (parse_timestamp(row[k]) for k in ("created_at","updated_at"))
        timely = bool(created and updated and created<=updated<=now<=created+timedelta(minutes=15))
        if not db.execute("INSERT OR IGNORE INTO first_seen VALUES(?,?,?,?,?)",
                (article,now.isoformat(),row["created_at"],row["updated_at"],timely)).rowcount:
            overlap += 1
            continue
        db.executemany("INSERT INTO mentions VALUES(?,?,?)",
                       [(article,s,g) for s,g in scan([row],names)])
    db.execute("INSERT INTO checks VALUES(?,?,?)",(now.isoformat(),len(rows),overlap))
    return len(rows),overlap


if __name__ == "__main__":
    settings = Settings.from_env()
    market = AlpacaMarketData(settings.alpaca_api_key,settings.alpaca_secret_key,timeout=8)
    names = set(watchlist(Path.cwd()))
    FILE.parent.mkdir(exist_ok=True,parents=True)
    with closing(sqlite3.connect(FILE)) as db:
        while utc_now()<END:
            try:
                rows = market._get("/v1beta1/news?limit=50&sort=desc&include_content=false")["news"]
                now = utc_now()
                if now>=END:
                    break
                with db:
                    print(now,record(db,rows,names,now),flush=True)
            except Exception as exc:
                print(utc_now(),type(exc).__name__,flush=True)
            sleep(60)
