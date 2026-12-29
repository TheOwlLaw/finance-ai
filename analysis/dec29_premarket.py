"""Delayed premarket quote comparisons. No order path or signal changes."""
from pathlib import Path
from datetime import timedelta
import sys
from time import sleep
from analysis.forecast_watch import publish
from finance_ai.afternoon_breadth import load
from finance_ai.form4_forward import clients
from finance_ai.inventory_quotes import boundary, MissingQuote
from finance_ai.timeutils import parse_timestamp,utc_now
from finance_ai.trial_qqq import midpoint

BASE = parse_timestamp("2026-12-28T20:59:55Z")
OPEN = parse_timestamp("2026-12-29T14:30Z")
TIMES = [parse_timestamp("2026-12-29T"+t+"Z") for t in ("12:35","13:30","14:09")]
FUNDS = ("SPY","QQQ","DBC")
LIMITS = dict(max_age_seconds=15,max_spread_bps=15,max_skew_seconds=5)
PLAN = dict(max_quote_age_seconds=15,max_spread_bps=15)


def gap(first,last,symbol):
    fund,spy = symbol,"SPY"
    low = last[fund]["bid"]/first[fund]["ask"]-last[spy]["ask"]/first[spy]["bid"]
    high = last[fund]["ask"]/first[fund]["bid"]-last[spy]["bid"]/first[spy]["ask"]
    return 100*low,100*high


def evaluate(record,at,now):
    checked = parse_timestamp(record["checked"])
    if record["at"]!=at.isoformat() or not at+timedelta(minutes=16)<=checked<=now or checked>=OPEN:
        raise ValueError("Invalid capture time")
    first,last = record["first"],record["last"]
    for quotes,t in ((first,BASE),(last,at)):
        if set(quotes)!=set(FUNDS):
            raise ValueError("Incomplete capture")
        for q in quotes.values():
            if q is not None:
                midpoint(q,t,PLAN)
    rows = []
    for s in FUNDS[1:]:
        row = {"Time UTC":at.strftime("%H:%M"),"Fund":s,"Relative to SPY":"No qualifying pair"}
        if all(q[s] and q["SPY"] and abs((parse_timestamp(q[s]["time"])-parse_timestamp(q["SPY"]["time"])).total_seconds())<=5 for q in (first,last)):
            lo,hi = gap(first,last,s)
            row.update({"Low (pp)":lo,"High (pp)":hi,
                        "Relative to SPY":"Ahead" if lo>0 else "Behind" if hi<0 else "Overlapping spreads"})
        rows.append(row)
    return rows


def report(root,now,write=False):
    rows = []
    for at in TIMES:
        path = root/"research_runs/dec29-premarket"/at.strftime("%H%M.json")
        if write and at+timedelta(minutes=16)<=now<OPEN and not path.exists():
            broker,market = clients()
            def sample(t):
                quotes = {}
                for s in FUNDS:
                    try:
                        quotes[s] = boundary(market,t,LIMITS,[s])[s]
                    except MissingQuote:
                        quotes[s] = None
                return quotes
            first,last = sample(BASE),sample(at)
            checked = parse_timestamp(broker.clock()["timestamp"])
            now = utc_now()
            if market.feed!="sip" or abs((now-checked).total_seconds())>30 or now>=OPEN:
                raise ValueError("Invalid source or clock")
            record = dict(at=at.isoformat(),checked=checked.isoformat(),first=first,last=last)
            evaluate(record,at,max(now,checked))
            if checked>now:
                raise ValueError("Future receipt")
            publish(path,record)
        if path.exists():
            rows.extend(evaluate(load(path),at,now))
    return rows


if __name__=="__main__":
    while utc_now()<OPEN:
        try:
            print(utc_now(),report(Path.cwd(),utc_now(),True),flush=True)
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now(),type(exc).__name__,flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(60)
