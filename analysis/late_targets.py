"""One late analyst revision basket, recorded before the December 24 session."""
from contextlib import closing
from datetime import timedelta
import json
from pathlib import Path
import sqlite3
from statistics import mean

from finance_ai.config import Settings
from finance_ai.form4_forward import clients
from finance_ai.headline_study import target_change
from finance_ai.insider_experiment import daily_prices
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import digest
from finance_ai.tagged_news import archive_path
from finance_ai.timeutils import parse_timestamp, utc_now

DAY = "2026-12-24"
CUTOFF = parse_timestamp("2026-12-24T00:00:00Z")
BASKET = ("COST","DIS","WMT")
PIN = "bd99ef82e63cec307b3bedf9110d5b5cb084bc3ba6c59c1e1483bc8155954cca"


def select(rows, plan, cutoff=CUTOFF):
    chosen, seen = {}, set()
    for article, version, symbol, title, created, observed in rows:
        if article in seen:
            continue
        seen.add(article)
        start, end = parse_timestamp(created), parse_timestamp(observed)
        if (not start or not end or symbol not in plan["issuers"] or end > cutoff
                or start < cutoff-timedelta(days=1)
                or not timedelta(hours=6) < end-start <= timedelta(hours=24)):
            continue
        if title.count("$") == 2 and target_change(plan, symbol, title) == "up":
            chosen.setdefault(symbol, [article, version, created, observed, digest(title)])
    return chosen


def inputs(cutoff=CUTOFF):
    path = archive_path(Settings.from_env().database_path)
    plan = json.loads(Path("config/issuer_headline_v2.json").read_bytes())
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        rows = db.execute("SELECT article,version,symbols,title,created,observed FROM stories ORDER BY rowid")
        return select(rows,plan,cutoff)


def score(raw, basket=BASKET, day=DAY):
    growth = {}
    for s in (*basket,"SPY"):
        bars = daily_prices(raw[s])
        if set(bars) != {day}:
            raise ValueError("Wrong forecast session")
        growth[s] = bars[day]["c"]/bars[day]["o"]
    gaps = {s:100*(growth[s]*.999/1.001-growth["SPY"]) for s in basket}
    gap = mean(gaps.values())
    return dict(components_pp=gaps, net_excess_pp=gap, beat=gap>1e-10)


def check():
    records = inputs()
    if tuple(sorted(records)) != BASKET or digest(records) != PIN:
        raise ValueError("Source records changed")
    broker, market = clients()
    day, = broker.calendar(DAY,DAY)
    now = parse_timestamp(broker.clock()["timestamp"])
    end = stamp(day,"close")
    if day["date"] != DAY or abs((utc_now()-now).total_seconds())>30:
        raise ValueError("Session mismatch")
    if now < end+timedelta(minutes=16):
        return dict(status="pending", symbols=BASKET)
    raw = market.daily_bars_batch((*BASKET,"SPY"), DAY,end.isoformat())
    return dict(status="scored", checked=now.isoformat(), raw=raw, source=PIN, **score(raw))


if __name__ == "__main__":
    print({k:v for k,v in check().items() if k!="raw"})

def receipt_counts(rows, cutoffs):
    """Count first versions only, independently of headline content."""
    counts = {c: {"By cutoff": 0, "After cutoff": 0, "Timing eligible": 0} for c in cutoffs}
    seen = set()
    for article, created, observed in rows:
        if article in seen:
            continue
        seen.add(article)
        start, end = parse_timestamp(created), parse_timestamp(observed)
        if not start or not end or end < start:
            continue
        for cutoff, row in counts.items():
            if cutoff-timedelta(days=1) <= start < cutoff:
                if end > cutoff:
                    row["After cutoff"] += 1
                else:
                    row["By cutoff"] += 1
                    if end-start > timedelta(hours=6):
                        row["Timing eligible"] += 1
    return counts


def archived_receipts(cutoffs):
    path = archive_path(Settings.from_env().database_path)
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        return receipt_counts(db.execute("SELECT article,created,observed FROM stories ORDER BY rowid"), cutoffs)
