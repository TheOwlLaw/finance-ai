"""Prospective long-only comparison for explicit stock support in reported headlines."""
from datetime import timedelta
from pathlib import Path
import sys
from time import sleep

from analysis import statement_hour_pairs as search
from analysis.forecast_watch import publish
from analysis.praise_forward import CAL, PEER, measure, session, digest, utc_now, parse_timestamp, load
from finance_ai.config import Settings
from finance_ai.official_statements import reports

BASE = Path("research_runs/endorsement-quotes-v1")
START = parse_timestamp("2026-12-29T10:20Z")
STOP = parse_timestamp("2027-01-28T20:44:55Z")


def receipts(root, database, now):
    for row in reports(database,search.stock_wording):
        if search.attributed_stock(row["headline"],row["url"]):
            yield dict(row,source="trader")
    for path in sorted((root/search.BASE).glob("*.json")):
        record = load(path)
        if record.get("evidence_version")!=1 or "error" in record:
            continue
        search.verify(record)
        end = parse_timestamp(record["end"])
        if end>now or not search.summary([record],search.COUNT,origin=search.START)["paired"]:
            continue
        for arm in search.LABELS:
            for item in record["details"][arm].values():
                if item["stock"]:
                    yield dict(**item["stock"],headline=item["title"],url=item["url"],
                               observed=record["end"],published=item["published"],source=arm)


def candidates(rows,now):
    seen = set()
    for row in sorted(rows,key=lambda r:(parse_timestamp(r["observed"]),r["url"],r["source"])):
        observed,published = map(parse_timestamp,(row["observed"],row["published"]))
        symbol = row["symbol"]
        if (not published or not START<=published<=observed<=now or observed>=STOP
                or observed-published>timedelta(minutes=15) or symbol not in PEER):
            continue
        start,end = session(CAL,observed)
        key = symbol,end.date()
        if key in seen:
            continue
        seen.add(key)
        yield dict(symbol=symbol,peer=PEER[symbol],receipt=observed.isoformat(),
                   identity=digest(row),start=start.isoformat(),end=end.isoformat()),row


def report(root,database,write=False):
    now = utc_now()
    folder = root/BASE
    rows = list(receipts(root,database,now))
    selected = []
    misses = conflicts = 0
    for event,row in candidates(rows,now):
        path = folder/"calls"/(event["end"][:10]+"-"+event["symbol"]+".json")
        start = parse_timestamp(event["start"])
        if write and not path.exists():
            at = utc_now()
            if at<start:
                publish(path,dict(event=event,source=row,registered=at.isoformat()))
        if not path.exists():
            misses += int(now>=start)
            continue
        saved = load(path)
        frozen = saved["event"]
        source = saved["source"]
        registered = parse_timestamp(saved["registered"])
        if (source not in rows or registered>utc_now()
                or (frozen,source) not in candidates([source],registered)
                or frozen["symbol"]!=event["symbol"] or frozen["end"]!=event["end"]
                or registered>=parse_timestamp(frozen["start"])):
            raise ValueError("Invalid endorsement registration")
        conflicts += int(frozen!=event)
        selected.append(frozen)
    if len(list((folder/"calls").glob("*.json")))!=len(selected):
        raise ValueError("Missing source evidence")
    return dict(missed=misses,conflicts=conflicts,rows=measure(folder/"scores",selected,now,write))


if __name__=="__main__":
    root = Path.cwd()
    database = Settings.from_env(root).database_path
    while utc_now()<STOP+timedelta(days=7):
        try:
            data = report(root,database,True)
            print(utc_now(),len(data["rows"]),"registered",data["missed"],"missed",data["conflicts"],"conflicts",flush=True)
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now(),type(exc).__name__,flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(120)
