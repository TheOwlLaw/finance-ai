"""Delayed news continuation. Choose the stock on relative strength, otherwise SPY."""
from math import isfinite
from pathlib import Path
from analysis.news_continuation import (MIN, Settings, archive_path, closing, sqlite3,
    clients, eligible, stamp, parse_timestamp)
from analysis.tagged_outcome import selection, digest, utc_now
from analysis.forecast_watch import publish
from analysis.disclosed_outcome import latest, replay, load

ROOT = Path("research_runs/delayed-news-v1")
PIN = "54304848fa0431dd3c74ba3a7b4c6cbbb136acaacccea4c984b526eaaa9e2024"


def signal(raw, symbol, start):
    def move(s):
        bars = raw[s]
        if [parse_timestamp(b["t"]) for b in bars] != [start+i*MIN for i in range(6)]:
            raise ValueError("Missing signal data")
        prices = [b["o"] for b in bars]
        if not all(isfinite(p) and p>0 for p in prices):
            raise ValueError("Invalid price")
        return prices[-1]/prices[0]-1
    return 100*(move(symbol)-move("SPY"))


def result(raw, symbol, t, x):
    entry, end = t+50*MIN, t+80*MIN
    scored = replay([symbol],entry,end,raw)
    if not scored["entered"] or scored["gap_pp"] is None:
        return dict(status="unpaired", stage="entry" if scored["rejected"] else "exit",
                    reasons=scored["rejected"] or scored["exit_issues"])
    net = scored["gap_pp"]
    def growth(name):
        def mid(key):
            quote = raw[key][name]
            return (quote["ap"]+quote["bp"])/2
        return mid("last")/mid("first")
    gross = 100*(growth(symbol)-growth("SPY"))
    def crossed(name):
        return raw["last"][name]["bp"]/raw["first"][name]["ap"]
    def favorable(name):
        return raw["last"][name]["ap"]/raw["first"][name]["bp"]
    return dict(status="measured",stock_net_pp=net,rule_pp=net if x>0 else 0.,
                spread_only_pp=100*(crossed(symbol)-growth("SPY")),
                low=100*(crossed(symbol)-favorable("SPY")),
                high=100*(favorable(symbol)-crossed("SPY")),
                price_gap_pp=gross, direction_correct=x*gross>0 if x and gross else None)


def capture(market, symbol, t, x, root=Path(".")):
    entry, end = t+50*MIN, t+80*MIN
    now = utc_now()
    if now < end+16*MIN:
        return dict(status="pending", due=(end+16*MIN).isoformat())
    path = root/ROOT/(symbol+t.strftime("-%Y%m%d-%H%M.json"))
    if not path.exists() and market is None:
        return dict(status="awaiting quotes")
    if not path.exists():
        raw = dict(first=latest(market,entry,[symbol]), last=latest(market,end,[symbol]))
        publish(path,dict(symbol=symbol,start=t.isoformat(),checked=now.isoformat(),raw=raw))
    saved = load(path)
    if (saved["symbol"]!=symbol or saved["start"]!=t.isoformat()
            or not end+16*MIN<=parse_timestamp(saved["checked"])<=now):
        raise ValueError("Changed evidence")
    return result(saved["raw"],symbol,t,x)


def assessment(root, market=None):
    call = load(root/ROOT/"call.json")
    if digest(call)!=PIN:
        raise ValueError("Changed prediction")
    s = call["symbol"]
    pair = call["pair"]
    if market is not None and selection(root,Settings.from_env().database_path)[s]!=pair:
        raise ValueError("Changed receipt")
    t = parse_timestamp(pair["trader"])
    x = signal(call["raw"],s,t)
    if (parse_timestamp(call["checked"])>utc_now() or not t+22*MIN<=parse_timestamp(call["checked"])<t+50*MIN
            or call["pick"]!=("NVDA" if x>0 else "SPY") or call["initial_pp"]!=x):
        raise ValueError("Invalid call")
    return call, capture(market,s,t,x,root)


def prospective(market):
    call, row = assessment(Path.cwd(),market)
    print(call["symbol"],call["initial_pp"],call["pick"],row,flush=True)
    return row


def historical(broker, market):
    path = archive_path(Settings.from_env().database_path)
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        rows = db.execute("""SELECT observed,created,symbols FROM stories WHERE timely=1
            AND article!='' AND article NOT GLOB '*[^0-9]*'
            AND observed>='2026-12-16' AND observed<'2026-12-29'""").fetchall()
    calendar = {r["date"]:r for r in broker.calendar("2026-12-16","2026-12-28")}
    for day,s,t in eligible(rows,calendar):
        if t+81*MIN>stamp(calendar[day],"close"):
            continue
        path = ROOT/(s+t.strftime("-%Y%m%d-%H%M-signal.json"))
        if not path.exists():
            publish(path,market.adjusted_minutes_batch([s,"SPY"],t.isoformat(),(t+5*MIN).isoformat()))
        x = signal(load(path),s,t)
        print(day,s,round(x,4),capture(market,s,t,x),flush=True)


if __name__=="__main__":
    broker,market = clients()
    if market.feed!="sip":
        raise ValueError("Expected SIP")
    import sys
    from time import sleep
    if "--watch" in sys.argv:
        while utc_now()<parse_timestamp("2026-12-29T21:00Z"):
            try:
                row = prospective(market)
                if row["status"]!="pending":
                    break
                sleep(max(1,min(300,(parse_timestamp(row["due"])-utc_now()).total_seconds())))
            except Exception as exc:
                print(utc_now(),type(exc).__name__,flush=True)
                sleep(120)
    else:
        prospective(market)
        historical(broker,market)
