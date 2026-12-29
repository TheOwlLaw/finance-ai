"""Fixed first-month quote simulation independent of broker order completion."""
from datetime import timedelta
from pathlib import Path
import json
from time import sleep
import sys

from analysis.selector_forward import inputs, check, due, clients, parse_timestamp, utc_now, load, publish
from finance_ai.inventory_quotes import boundary, MissingQuote
from finance_ai.trial_qqq import midpoint, DELAY

BASE = Path("research_runs/selector-daily-v1")
NAMES = ["DBC","QQQ","SPY"]


def observation(root, at, plan, now, market):
    if now < at+DELAY:
        return None
    path = root/BASE/at.strftime("%Y%m%d-%H%M%S.json")
    limits = dict(max_age_seconds=plan["max_quote_age_seconds"],max_spread_bps=plan["max_spread_bps"],
                  max_skew_seconds=plan["max_mark_skew_seconds"])
    if not path.exists():
        if market is None:
            return None
        if market.feed!="sip":
            raise ValueError("Expected SIP")
        try:
            quotes = boundary(market,at,limits,NAMES)
        except MissingQuote as exc:
            publish(path,dict(at=at.isoformat(),checked=now.isoformat(),missing=str(exc)))
        else:
            publish(path,dict(at=at.isoformat(),checked=now.isoformat(),quotes=quotes))
    record = load(path)
    if record["at"]!=at.isoformat() or not at+DELAY<=parse_timestamp(record["checked"])<=now:
        raise ValueError("Invalid observation")
    if "missing" in record:
        return {}
    quotes = record["quotes"]
    times = [parse_timestamp(q["time"]) for q in quotes.values()]
    if sorted(quotes)!=NAMES or (max(times)-min(times)).total_seconds()>limits["max_skew_seconds"]:
        raise ValueError("Unaligned prices")
    for q in quotes.values():
        midpoint(q,at,plan)
    return quotes


def score(entry, exit_quotes, bps):
    fee = bps/10000
    moves = {s:100*(exit_quotes[s]["bid"]*(1-fee)/(entry[s]["ask"]*(1+fee))-1) for s in NAMES}
    return {**{s+" (%)":v for s,v in moves.items()},
            "QQQ vs SPY (pp)":moves["QQQ"]-moves["SPY"],
            "DBC vs SPY (pp)":moves["DBC"]-moves["SPY"]}


def replay(root, days, plan, now, market=None):
    opening = due(days[0]).replace(hour=9,minute=30)
    for m in range(plan["entry_window_start_minutes_after_open"],plan["entry_window_end_minutes_after_open"]):
        at = opening+timedelta(minutes=m)
        entry = observation(root,at,plan,now,market)
        if entry is None:
            return f"Awaiting delayed quotes for {at:%H:%M} Eastern",[]
        if entry:
            break
    else:
        return "No qualifying entry",[]
    rows = []
    for day in days:
        close = due(day).replace(hour=15,minute=59,second=55)
        if close+DELAY>now:
            break
        quotes = observation(root,close,plan,now,market)
        if quotes:
            rows.append(dict(Session=day,Status="Measured",**score(entry,quotes,plan["cost_bps_each_fill"])))
        else:
            rows.append(dict(Session=day,Status="Pending" if quotes is None else "Failed quote checks"))
    return f"Simulated entry at {at:%H:%M} Eastern",rows


def report(root, now, write=False):
    days = inputs(root)[0][399:420]
    call = check(root,now)[0]
    if (call.get("target"),call.get("momentum"),call["start"],call["end"])!=("QQQ","DBC",days[0],days[-1]):
        raise ValueError("Unexpected selection")
    plan = json.loads((root/"config/paper_trial_v1.json").read_bytes())
    market = None
    if write and now>=due(days[0]).replace(hour=9,minute=51):
        broker,market = clients()
        if abs((parse_timestamp(broker.clock()["timestamp"])-now).total_seconds())>30:
            raise ValueError("Clock mismatch")
    return replay(root,days,plan,now,market)


if __name__=="__main__":
    while True:
        try:
            status,rows = report(Path.cwd(),utc_now(),True)
            print(utc_now(),status,len(rows),flush=True)
            if len(rows)==21 or status=="No qualifying entry":
                break
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now(),type(exc).__name__,flush=True)
        if "--watch" not in sys.argv or utc_now()>due("2027-02-04"):
            break
        sleep(300 if utc_now()<due("2026-12-29") else 1800)
