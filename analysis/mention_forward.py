"""Prospective company mention vs SPY. Read-only archive and SIP quotes."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
from time import sleep
from analysis.statement_companies import symbols, ALIASES
from analysis.statement_replay import BASE, windows, load, publish, score, latest, clients, MIN
from analysis.delayed_news import digest, parse_timestamp, utc_now, Settings

ROOT = Path("research_runs/mention-forward-v1")
PIN = "9e92d9070ecf0b410650e713e265d121a1de314a4e82aac625b8a7d5b1f08f00"
START = parse_timestamp("2026-12-29T20:20Z")
STOP = parse_timestamp("2027-01-29T21:20Z")


def candidates(records, now, cal):
    used = set()
    for event,title,p,r in records:
        pub,seen = parse_timestamp(p),parse_timestamp(r)
        if not pub or not START<=pub<=seen<=now or seen-pub>15*MIN:
            continue
        names = symbols(title)
        if len(names)!=1:
            continue
        item = {"First saved (UTC)":seen.strftime("%Y-%m-%d %H:%M:%S"),"Ticker":names[0]}
        for s,t,u in windows([item],cal):
            key = s+t.strftime("-%Y%m%d")
            if key in used:
                continue
            used.add(key)
            yield key,t,u,dict(pin=PIN,event=event,title=title,received=r,published=p,
                               symbol=s,entry=t.isoformat(),exit=u.isoformat())


def report(root, database, online=False):
    calendar = load(root/BASE/"calendar.json")[1:22]
    if digest([ALIASES,calendar])!=PIN:
        raise ValueError("Study inputs changed")
    now = utc_now()
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        records = db.execute("""SELECT v.id,v.title,v.published_at,v.retrieved_at
            FROM event_versions v JOIN events e ON e.id=v.event_id
            WHERE e.provider IN ('Market-Moving Statements','Breaking World News')
            AND v.version=1 AND v.authority='secondary_news' AND v.retrieved_at>=?
            AND v.retrieved_at<? ORDER BY v.retrieved_at,v.id""",
            (START.isoformat(),STOP.isoformat())).fetchall()
    rows = []
    market = None
    for key,t,u,plan in candidates(records,now,calendar):
        s = plan["symbol"]
        path = root/ROOT/(key+".json")
        quotes = root/ROOT/(key+"-quotes.json")
        row = {"Ticker":s,"Entry (ET)":t.strftime("%Y-%m-%d %H:%M")}
        rows.append(row)
        if online and not path.exists() and utc_now()<t:
            at = utc_now()
            if at<t:
                publish(path,dict(plan=plan,at=at.isoformat()))
        if not path.exists():
            row["Status"] = "Missed" if now>=t else "Awaiting registration"
            continue
        saved = load(path)
        at = parse_timestamp(saved["at"])
        if saved["plan"]!=plan or not parse_timestamp(plan["received"])<=at<t or at>utc_now():
            raise ValueError("Invalid registration")
        row["Status"] = "Registered"
        if now<u+16*MIN:
            continue
        if online and not quotes.exists():
            if market is None:
                _,market = clients()
            try:
                publish(quotes,[latest(market,v,[s]) for v in (t,u)])
            except Exception as exc:
                print(key,type(exc).__name__,flush=True)
        if quotes.exists():
            row.update(score(s,(t,u),load(quotes)))
        else:
            row["Status"] = "Awaiting quotes"
    return rows


if __name__=="__main__":
    watch = "--watch" in sys.argv
    while True:
        try:
            rows = report(Path.cwd(),Settings.from_env().database_path,watch)
            print(utc_now(),len(rows),rows[-3:],flush=True)
            if utc_now()>=STOP and not any(r["Status"]=="Awaiting quotes" for r in rows):
                if watch:
                    publish(ROOT/"finished.json",dict(pin=PIN,rows=rows))
                break
        except Exception as exc:
            if not watch:
                raise
            print(utc_now(),type(exc).__name__,flush=True)
        if not watch:
            break
        sleep(120)
