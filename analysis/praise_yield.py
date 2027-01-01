"""Audit independent endorsement search yield without changing eligibility."""
from contextlib import closing
from datetime import timedelta
from pathlib import Path
import sqlite3
import unicodedata
from analysis.praise_coverage import ARCHIVE,START,STOP,WINDOW
from finance_ai.executive_praise import praise
from finance_ai.official_statements import classify
from finance_ai.timeutils import parse_timestamp,utc_now


def headline(title):
    text = " ".join(unicodedata.normalize("NFKC",title).casefold().split())
    core,sep,source = text.rpartition(" - ")
    return core if sep and core and source else text


def measure(rows,now):
    seen = {}
    result = dict(receipts=0,repeats=0,unique=0,stale=0,attributed=0,executive=0,timely=0)
    for title,published,received,started,completed in sorted(rows,key=lambda r:parse_timestamp(r[4])):
        p,r,a,b = map(parse_timestamp,(published,received,started,completed))
        if not (p<=r and a<=r<=b<=now and b-a<timedelta(minutes=10)) or b>=STOP:
            continue
        key = headline(title)
        if not key:
            continue
        repeat = key in seen and b-seen[key]<timedelta(days=7)
        if not repeat:
            seen[key] = b
        if b<START:
            continue
        result["receipts"] += 1
        if repeat:
            result["repeats"] += 1
            continue
        result["unique"] += 1
        result["stale"] += int(b-p>WINDOW)
        executive = praise(title)
        if executive or classify(title):
            result["attributed"] += 1
        if executive:
            result["executive"] += 1
            result["timely"] += int(p>=START and b-p<=WINDOW)
    return result


def audit(root,now):
    with closing(sqlite3.connect((root/ARCHIVE).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        rows = db.execute("""SELECT h.title,h.source_time,h.received,p.started,p.completed
            FROM headlines h JOIN polls p ON h.poll_id=p.id AND h.kind=p.kind
            WHERE h.kind='endorsement' AND h.time_basis='rss_date' AND p.status='ok'""")
        return measure(rows,now)


if __name__=="__main__":
    print(audit(Path.cwd(),utc_now()))
