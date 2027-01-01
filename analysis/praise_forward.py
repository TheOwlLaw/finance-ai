"""Prospective executive praise comparison. No submission or portfolio changes."""
from datetime import timedelta
from pathlib import Path
from time import sleep
from analysis.praise_peers import LIMITS, session, boundary, clients, review, Settings, parse_timestamp, utc_now
from finance_ai.dbc_range_report import DATES
from finance_ai.inventory_quotes import MissingQuote
from finance_ai.afternoon_breadth import load
from finance_ai.strategy_experiment import digest

PEER = {s:f for f,names in {"SMH":"AMD NVDA INTC","XLK":"AAPL MSFT","XLC":"GOOGL META",
        "XLY":"AMZN TSLA GM F","XLI":"CAT BA LMT","XLV":"PFE"}.items() for s in names.split()}
CAL = [dict(date=d,open="09:30",close="16:00") for d in DATES]
START = parse_timestamp("2026-12-29T09:15Z")
STOP = parse_timestamp("2027-01-28T20:44:55Z")
BASE = Path("research_runs/praise-forward-v1")


def events(rows,now,*,max_age=timedelta(minutes=15)):
    used = set()
    for r in sorted(rows,key=lambda x:(parse_timestamp(x["observed"]),x["url"])):
        t,p = (parse_timestamp(r[k]) for k in ("observed","published"))
        s = r["symbol"]
        if not (START<=p<=t<=now and t<STOP and t-p<=max_age and s in PEER):
            continue
        start,end = session(CAL,t)
        key = (s,end.date())
        if key in used:
            continue
        used.add(key)
        yield dict(symbol=s,peer=PEER[s],receipt=t.isoformat(),identity=digest(r),
                   start=start.isoformat(),end=end.isoformat())


def score(event,quotes):
    first,last = quotes
    def move(s):
        return 100*(last[s]["bid"]/first[s]["ask"]*9990/10010-1)
    stock = move(event["symbol"])
    return {"Stock (%)":stock,"vs SPY (pp)":stock-move("SPY"),"vs peer (pp)":stock-move(event["peer"])}


def report(root,database,write=False):
    now = utc_now()
    return measure(root/BASE,events(review(database),now),now,write)


def measure(folder,selected,now,write):
    rows = []
    for event in selected:
        start,end = map(parse_timestamp,(event["start"],event["end"]))
        due = end+timedelta(minutes=16,seconds=5)
        path = folder/(end.date().isoformat()+"-"+event["symbol"]+".json")
        row = {"Stock":event["symbol"],"Peer":event["peer"],"Entry":event["start"],"Status":"Pending"}
        rows.append(row)
        if now<due:
            continue
        if not path.exists() and write:
            from analysis.forecast_watch import publish
            broker,market = clients()
            checked = parse_timestamp(broker.clock()["timestamp"])
            day, = broker.calendar(str(end.date()),str(end.date()))
            if (checked<due or abs((utc_now()-checked).total_seconds())>30 or market.feed!="sip"
                    or day["open"]!="09:30" or day["close"]!="16:00" or day["date"]!=str(end.date())):
                raise ValueError("Clock, calendar or feed changed")
            symbols = (event["symbol"],event["peer"],"SPY")
            try:
                quotes = [boundary(market,t,LIMITS,symbols) for t in (start,end)]
            except MissingQuote:
                quotes = None
            publish(path,dict(event=event,quotes=quotes,checksum=digest([event,quotes]),checked=checked.isoformat()))
        if not path.exists():
            row["Status"] = "Awaiting quotes"
            continue
        data = load(path)
        quotes = data["quotes"]
        if (data["event"]!=event or data["checksum"]!=digest([event,quotes])
                or not due<=parse_timestamp(data["checked"])<=utc_now()):
            raise ValueError("Changed evidence")
        if quotes is None:
            row["Status"] = "Quote checks failed"
        else:
            row.update(score(event,quotes),Status="Measured")
    return rows


if __name__=="__main__":
    while utc_now()<STOP+timedelta(days=7):
        try:
            print(utc_now(),len(report(Path.cwd(),Settings.from_env().database_path,True)),"eligible",flush=True)
        except Exception as exc:
            print(utc_now(),type(exc).__name__,flush=True)
        sleep(900)
