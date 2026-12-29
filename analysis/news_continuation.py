"""Post-receipt continuation diagnostic. Research only, no order submission."""
from contextlib import closing
from datetime import timedelta
from math import isfinite
import sqlite3
from statistics import mean

from finance_ai.config import Settings
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import NY
from finance_ai.tagged_news import archive_path
from finance_ai.timeutils import parse_timestamp

MIN = timedelta(minutes=1)


def eligible(rows, calendar):
    used = set()
    for observed, created, symbol in sorted(rows):
        at = parse_timestamp(observed)
        if not timedelta(0) <= at-parse_timestamp(created) <= 15*MIN:
            raise ValueError("Receipt outside freshness window")
        date = at.astimezone(NY).date().isoformat()
        day = calendar.get(date)
        start = at.replace(second=0,microsecond=0)+MIN
        if (not day or at<stamp(day,"open") or start+37*MIN>stamp(day,"close")
                or not symbol or "," in symbol or symbol=="SPY" or (date,symbol) in used):
            continue
        used.add((date,symbol))
        yield date,symbol,start


def score(raw,symbol,start):
    def prices(s):
        bars = raw[s]
        if [parse_timestamp(b["t"]) for b in bars] != [start+i*MIN for i in range(37)]:
            raise ValueError("Missing or misaligned minute")
        values = [float(bars[i]["o"]) for i in (0,5,6,36)]
        if not all(isfinite(x) and x>0 for x in values):
            raise ValueError("Invalid prices")
        a,b,c,d = values
        return b/a-1,d/c-1
    x,y = prices(symbol)
    a,b = prices("SPY")
    return 100*(x-a),100*(y-b)


def main():
    path = archive_path(Settings.from_env().database_path)
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        rows = db.execute("""SELECT observed,created,symbols FROM stories
            WHERE timely=1 AND article!='' AND article NOT GLOB '*[^0-9]*'
            AND observed>='2026-12-16' AND observed<'2026-12-25'""").fetchall()
    broker,market = clients()
    if market.feed!="sip":
        raise ValueError("Expected SIP")
    calendar = {r["date"]:r for r in broker.calendar("2026-12-01","2026-12-24")}
    groups = {}
    for date,symbol,start in eligible(rows,calendar):
        groups.setdefault((date,start),[]).append(symbol)
    results = {}
    controls = {}
    days = sorted(calendar)
    for (date,start),names in groups.items():
        raw = market.adjusted_minutes_batch([*names,"SPY"],start.isoformat(),(start+36*MIN).isoformat())
        for s in names:
            first,after = score(raw,s,start)
            signed = after if first>0 else -after if first<0 else 0
            results.setdefault(date,[]).append(signed)
            print(date,s,round(first,4),round(after,4))
        prior = days[days.index(date)-5:days.index(date)]
        if len(prior)!=5:
            raise ValueError("Missing matched sessions")
        for day in prior:
            t = stamp(calendar[day],"open")+(start-stamp(calendar[date],"open"))
            if t+37*MIN>stamp(calendar[day],"close"):
                raise ValueError("Short control session")
            sample = market.adjusted_minutes_batch([*names,"SPY"],t.isoformat(),(t+36*MIN).isoformat())
            for s in names:
                first,after = score(sample,s,t)
                controls.setdefault(date,[]).append(after if first>0 else -after if first<0 else 0)
    print(len(rows),"reports",sum(map(len,results.values())),"ticker-days")
    daily = [mean(v) for v in results.values()]
    print("daily",daily,"equal-day mean",mean(daily))
    baseline = [mean(controls[d]) for d in results]
    print("matched",baseline,"equal-day mean",mean(baseline),"difference",mean(daily)-mean(baseline))


if __name__ == "__main__":
    main()
