"""Freeze sector comparisons before the open for registered late purchase baskets."""
from datetime import timedelta
from pathlib import Path
from statistics import mean
from time import sleep
import sys

from analysis import late_purchases as study
from analysis.purchase_sectors import FUNDS, peer
from finance_ai.afternoon_breadth import load
from finance_ai.insider_experiment import daily_prices
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import parse_timestamp, utc_now

RULE = digest(["late-purchase-sector-v1", FUNDS, 21, 7, study.POLICY])


def assign(date, names, history):
    days = history["days"]
    prices = {s: daily_prices(v) for s,v in history["raw"].items()}
    if len(days) != 22 or days != sorted(set(days)) or days[-1] >= date:
        raise ValueError("Invalid pre-entry calendar")
    if any(set(prices[s]) != set(days) for s in [*FUNDS,"SPY"]):
        raise ValueError("Incomplete sector history")
    if any(set(prices[s])-set(days) for s in names):
        raise ValueError("Unexpected stock session")
    return {s:peer(days+[date],prices,date,s,21)[0] for s in names}


def growth(day, data, symbol):
    bars = daily_prices(data["daily"][symbol])
    minute, = data["minutes"][symbol]
    if set(bars) != {day["date"]} or parse_timestamp(minute["t"]) != study.stamp(day,"open")+timedelta(minutes=7):
        raise ValueError("Wrong session or entry minute")
    price = float(minute["o"])
    if not 0 < price < float("inf"):
        raise ValueError("Invalid minute price")
    return bars[day["date"]]["c"]/price


def attribution(day, picks, saved, funds):
    stock = study.score(day,sorted(picks),saved["raw"])
    if stock != saved["gap_pp"]:
        raise ValueError("Primary score changed")
    spy = growth(day,saved["raw"],"SPY")
    sector = 100*mean(growth(day,funds,s)-spy if s else 0. for s in picks.values())
    return dict(stock_pp=stock, sector_pp=sector, residual_pp=stock-sector)


def check(root, day, state, write):
    date = day["date"]
    folder = root/"research_runs/late-purchases-v1"
    call = load(folder/(date+".call.json"))
    names = sorted(call["records"])
    opening = study.stamp(day,"open")
    path = folder/(date+".peers.json")
    source = digest([RULE,call])
    if not path.exists():
        if utc_now() >= opening:
            return dict(status="missed before open")
        if not write:
            return dict(status="awaiting peers")
        broker, market = study.clients()
        if market.feed != "sip":
            raise ValueError("Wrong feed")
        days = [r["date"] for r in broker.calendar((opening-timedelta(days=60)).date().isoformat(),date)
                if r["date"] < date][-22:]
        raw = market.daily_bars_batch(sorted(set(names+FUNDS+["SPY"])),days[0],days[-1]+"T23:59:59Z")
        history = dict(days=days,raw=raw)
        picks = assign(date,names,history)
        checked = max(study.checked_time(broker), utc_now())
        if not parse_timestamp(call["checked"]) <= checked < opening:
            raise ValueError("Registration window closed")
        study.publish(path,dict(source=source,history=history,picks=picks,checked=checked.isoformat()))
    locked = load(path)
    picks = assign(date,names,locked["history"])
    if (locked["source"] != source or picks != locked["picks"] or
            not parse_timestamp(call["checked"]) <= parse_timestamp(locked["checked"]) < opening
            or parse_timestamp(locked["checked"]) > utc_now()):
        raise ValueError("Invalid peer registration")
    labels = ", ".join(f"{s} / {f or 'SPY fallback'}" for s,f in picks.items())
    if state != "scored":
        return dict(status="registered",pairs=labels)
    saved = load(folder/(date+".result.json"))
    if saved["call"] != digest(call):
        raise ValueError("Wrong basket")
    ref = digest([locked,saved])
    result = folder/(date+".sector-result.json")
    if not result.exists():
        if not write:
            return dict(status="awaiting prices",pairs=labels)
        symbols = sorted(set(picks.values())-{None})
        funds = {}
        if symbols:
            _, market = study.clients()
            if market.feed != "sip":
                raise ValueError("Wrong feed")
            entry = opening+timedelta(minutes=7)
            funds = dict(daily=market.daily_bars_batch(symbols,date,study.stamp(day,"close").isoformat()),
                         minutes=market.adjusted_minutes_batch(symbols,entry.isoformat(),
                                                    (entry+timedelta(seconds=59)).isoformat()))
        attribution(day,picks,saved,funds)
        study.publish(result,dict(source=ref,funds=funds))
    record = load(result)
    if record["source"] != ref:
        raise ValueError("Changed sector inputs")
    return dict(status="scored",pairs=labels,**attribution(day,picks,saved,record["funds"]))


def report(root, database, write=False):
    rows, _ = study.review(root,database)
    sessions = {d["date"]:d for d,_ in study.schedule(root)}
    results = []
    for row in rows:
        if row["status"] not in ("pending","due","scored"):
            continue
        date = row["session"]
        try:
            item = check(root,sessions[date],row["status"],write)
        except Exception as exc:
            item = dict(status="unverified "+type(exc).__name__)
        results.append(dict(session=date,**item))
    return results


if __name__ == "__main__":
    while utc_now() < parse_timestamp("2027-02-04T00:00:00Z"):
        try:
            print(utc_now(),report(Path.cwd(),study.Settings.from_env().database_path,True),flush=True)
        except Exception as exc:
            print(utc_now(),type(exc).__name__,flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(300)
