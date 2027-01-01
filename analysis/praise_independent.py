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
from finance_ai.strategy_experiment import digest
from analysis.praise_forward import BASE as PRIMARY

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


def selected(records,now):
    indexed = {digest(r):r for r in records}
    for event in events(indexed.values(),now):
        r = indexed[event["identity"]]
        yield event,(r["url"],r["headline"],parse_timestamp(r["published"]))


def compare(row, event, identity, partner):
    row["Trader match"] = "None yet"
    if not partner:
        return
    other,other_identity,other_row = partner
    if identity!=other_identity:
        row["Trader match"] = "Different report or version"
        return
    row["Trader match"] = "Same report"
    for key,label in (("receipt","Receipt lead (min)"),("start","Entry lead (min)")):
        row[label] = round((parse_timestamp(other[key])-parse_timestamp(event[key])).total_seconds()/60,2)
    if row["Status"]==other_row["Status"]=="Measured":
        for label in ("vs SPY (pp)","vs peer (pp)"):
            row["Change "+label] = row[label]-other_row[label]


def report(root,database,write=False):
    now = utc_now()
    with closing(sqlite3.connect((root/ARCHIVE).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        independent = list(selected(receipts(db),now))
    if not independent:
        return []
    rows = measure(root/BASE,[e for e,_ in independent],now,write)
    primary = list(selected(review(database),now))
    observed = measure(root/PRIMARY,[e for e,_ in primary],now,False)
    partners = {(e["symbol"],e["end"]):(e,identity,row)
                for (e,identity),row in zip(primary,observed,strict=True)}
    for row,(event,identity) in zip(rows,independent,strict=True):
        compare(row,event,identity,partners.get((event["symbol"],event["end"])))
    return rows


if __name__=="__main__":
    while utc_now()<STOP+timedelta(days=7):
        try:
            print(utc_now(),len(report(Path.cwd(),Settings.from_env().database_path,True)),"eligible",flush=True)
        except Exception as exc:
            print(utc_now(),type(exc).__name__,flush=True)
        sleep(900)
