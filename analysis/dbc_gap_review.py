"""Read-only check of completed first-session gaps against delayed raw DBC trades."""
from datetime import timedelta
from urllib.parse import urlencode
from math import isfinite
from pathlib import Path
from analysis.delayed_news import clients, publish, load, parse_timestamp, utc_now, digest
from finance_ai.config import Settings
from finance_ai.storage import Database
from finance_ai.trial_ledger import read_trial_snapshot

BASE = Path("research_runs/dbc-gap-review")
DAY = "2026-12-29"
MIN = timedelta(minutes=1)


def inspect(first,last,bars,qty,cash,floor):
    start = first.replace(second=0,microsecond=0)
    end = last.replace(second=0,microsecond=0)
    stamps = [parse_timestamp(b["t"]) for b in bars]
    if stamps!=sorted(set(stamps)) or any(not start<=t<=end or t.second or t.microsecond for t in stamps):
        raise ValueError("Invalid minute sequence")
    lows = [float(b["l"]) for b in bars]
    if any(not isfinite(p) or p<=0 for p in lows):
        raise ValueError("Invalid low")
    low = min(lows)*qty+cash if lows else None
    return {"From UTC":first.strftime("%H:%M:%S"),"To UTC":last.strftime("%H:%M:%S"),
            "Minutes":round((last-first).total_seconds()/60,2),"Bars":len(bars),
            "Missing minutes":1+(end-start)//MIN-len(bars),
            "Low estimate ($)":round(low,3) if low is not None else None,
            "At or below stop":low<=floor if low is not None else None}


def bids(market,a,b):
    query = dict(symbols="DBC",feed="sip",start=a.isoformat(),end=b.isoformat(),sort="asc",limit=10000)
    seen = set()
    while True:
        page = market._get("/v2/stocks/quotes?"+urlencode(query))
        yield from page["quotes"].get("DBC",[])
        token = page.get("next_page_token")
        if not token:
            return
        if token in seen or len(seen)>=100:
            raise ValueError("Incomplete quote stream")
        seen.add(token)
        query["page_token"] = token


def bid_check(raw,a,b,qty,cash,floor):
    times = [a]
    values = []
    for q in raw:
        t = parse_timestamp(q["t"])
        if not times[-1]<=t<=b:
            raise ValueError("Quote outside interval or out of order")
        if 0<q["bp"]<=q["ap"] and isfinite(q["ap"]) and q["bs"]>0 and q["as"]>0:
            times.append(t)
            values.append(cash+qty*q["bp"])
    times.append(b)
    return {"Valid bids":len(values),"Bid low ($)":round(min(values),3) if values else None,
            "Bid at or below stop":min(values)<=floor if values else None,
            "Longest bid gap (s)":round(max((y-x).total_seconds() for x,y in zip(times,times[1:])),2)}


def report(root,snapshot,now,market=None):
    orders = [o for o in snapshot["orders"] if o["leg"]=="strategy" and o["execution_session"]==DAY]
    if len(orders)!=1 or orders[0]["symbol"]!="DBC" or orders[0]["status"]!="filled" or orders[0]["side"]!="buy":
        raise ValueError("Unexpected first-session trades")
    order = orders[0]
    qty = float(order["filled_qty"])
    plan = snapshot["plan"]
    initial = plan["initial_cash_each_leg"]
    cash = initial-qty*float(order["filled_avg_price"])*(1+plan["cost_bps_each_fill"]/10000)
    floor = initial-plan["strategy_loss_stop_dollars"]
    times = [parse_timestamp(m["observed_at"]) for m in snapshot["comparison_marks"] if m["execution_session"]==DAY]
    if times!=sorted(times) or any(t<parse_timestamp(order["filled_at"]) or t>now for t in times):
        raise ValueError("Invalid timeline")
    rows = []
    for a,b in zip(times,times[1:]):
        if b-a<5*MIN:
            continue
        path = root/BASE/(digest([a.isoformat(),b.isoformat()])+".json")
        if market is not None and now>=b+17*MIN and not path.exists():
            if market.feed!="sip":
                raise ValueError("Expected SIP")
            bars = market.minute_bars("DBC",a.replace(second=0,microsecond=0).isoformat(),b.isoformat())
            publish(path,dict(first=a.isoformat(),last=b.isoformat(),bars=bars,checked=utc_now().isoformat()))
        if not path.exists():
            continue
        saved = load(path)
        if (saved["first"]!=a.isoformat() or saved["last"]!=b.isoformat()
                or not b+17*MIN<=parse_timestamp(saved["checked"])<=utc_now()):
            raise ValueError("Changed receipt")
        row = inspect(a,b,saved["bars"],qty,cash,floor)
        extra = path.with_suffix(".bids")
        if market is not None and now>=b+17*MIN and not extra.exists():
            if market.feed!="sip":
                raise ValueError("Expected SIP")
            raw = list(bids(market,a,b))
            publish(extra,dict(pin=digest(saved),quotes=raw))
        if extra.exists():
            stream = load(extra)
            if stream["pin"]!=digest(saved):
                raise ValueError("Quote archive mismatch")
            row.update(bid_check(stream["quotes"],a,b,qty,cash,floor))
        rows.append(row)
    return rows


if __name__=="__main__":
    snap = read_trial_snapshot(Database(Settings.from_env().database_path),"momentum-forward-paper-v1")
    print(report(Path.cwd(),snap,utc_now(),clients()[1]))
