"""Measure the one-hour query's incremental coverage over actual trader receipts."""
from collections import Counter
from contextlib import closing
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
import sqlite3
import re

from analysis import statement_hour_pairs as search
from finance_ai.timeutils import parse_timestamp, utc_now

WINDOW = timedelta(minutes=15)


def trader(database,now):
    earliest = {}
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        for title,stamp in db.execute("""SELECT v.title,v.retrieved_at FROM event_versions v
                JOIN events e ON e.id=v.event_id WHERE e.provider IN
                ('Market-Moving Statements','Breaking World News') AND v.authority='secondary_news'
                AND v.retrieved_at>=?""",((search.START-WINDOW-timedelta(days=1)).date().isoformat(),)):
            at = parse_timestamp(stamp)
            if at and at<=now:
                key = sha256(" ".join(title.casefold().split()).encode()).hexdigest()
                earliest[key] = min(at,earliest.get(key,at))
    return earliest


def coverage(records,archive,now):
    elapsed = min(search.COUNT,max(0,(now-search.START)//search.STEP+1))
    records = [r for r in records if parse_timestamp(r["end"])<=now]
    stats = search.report(records,elapsed)["fresh"]
    seen = {}
    for row in records:
        if row.get("evidence_version")!=1 or not search.summary([row],elapsed,origin=search.START)["paired"]:
            continue
        at = parse_timestamp(row["end"])
        for key,item in row["details"]["hour"].items():
            published = parse_timestamp(item["published"])
            info = seen.setdefault(key,dict(times=set(),first=at,tracked=bool(item["symbols"])))
            info["chip"] = bool(re.search(r"\b(?:chips?|semiconductors?)\b",item["title"],re.I)
                                and re.search(r"\bexports?\b",item["title"],re.I))
            info["times"].add(published)
            info["first"] = min(info["first"],at)
    counts = Counter()
    for key,info in seen.items():
        if len(info["times"])!=1:
            counts["conflict"] += 1
            continue
        deadline = min(info["times"])+WINDOW
        first = info["first"]
        if first>deadline:
            counts["late"] += 1
        elif now<deadline:
            counts["pending"] += 1
        elif key not in archive or archive[key]>deadline:
            counts["extra"] += 1
            counts["tracked_extra"] += int(info["tracked"])
            counts["chip_extra"] += int(info["chip"])
        elif archive[key]>first:
            counts["earlier"] += 1
        else:
            counts["already_seen"] += 1
    return dict(counts,total=len(seen),paired=stats["paired"],excluded=stats["excluded"])


def report(root,database,now):
    records = [search.load(p) for p in (root/search.BASE).glob("*.json")]
    return coverage(records,trader(database,now),now)


if __name__=="__main__":
    root = Path.cwd()
    print(report(root,search.Settings.from_env(root).database_path,utc_now()))
