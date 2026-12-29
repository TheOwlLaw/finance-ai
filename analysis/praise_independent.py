"""Separate executive praise replay using independent RSS receipts."""
from contextlib import closing
from datetime import timedelta
from pathlib import Path
import sqlite3
from time import sleep
from urllib.parse import urlsplit

from analysis.praise_coverage import ARCHIVE
from analysis.praise_forward import events, measure, review, parse_timestamp, utc_now, Settings, STOP
from finance_ai.executive_praise import praise

BASE = Path("research_runs/praise-independent-v1")


def receipts(db):
    for url,title,published,received,started,completed in db.execute("""
        SELECT h.url,h.title,h.source_time,h.received,p.started,p.completed
        FROM headlines h JOIN polls p ON h.poll_id=p.id AND h.kind=p.kind
        WHERE h.kind='endorsement' AND h.time_basis='rss_date' AND p.status='ok'
        AND p.id>(SELECT min(id) FROM polls WHERE kind='endorsement' AND status='ok')"""):
        match = praise(title)
        if not match or not url.startswith("https://") or not urlsplit(url).hostname:
            continue
        p,r,a,b = map(parse_timestamp,(published,received,started,completed))
        if not all((p,r,a,b)) or not (p<=r and a<=r<=b and b-a<timedelta(minutes=10)):
            continue
        yield dict(**match,url=url,headline=title,published=published,observed=completed,received=received)


def report(root,database,write=False):
    now = utc_now()
    with closing(sqlite3.connect((root/ARCHIVE).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        independent = list(events(receipts(db),now))
    primary = {(e["symbol"],e["end"]):e for e in events(review(database),now)}
    rows = measure(root/BASE,independent,now,write)
    for row,event in zip(rows,independent,strict=True):
        partner = primary.get((event["symbol"],event["end"]))
        row["Trader also eligible"] = bool(partner)
        row["Entry lead (min)"] = (round((parse_timestamp(partner["start"])-
              parse_timestamp(event["start"])).total_seconds()/60,2) if partner else None)
    return rows


if __name__=="__main__":
    while utc_now()<STOP+timedelta(days=7):
        try:
            print(utc_now(),len(report(Path.cwd(),Settings.from_env().database_path,True)),"eligible",flush=True)
        except Exception as exc:
            print(utc_now(),type(exc).__name__,flush=True)
        sleep(900)
