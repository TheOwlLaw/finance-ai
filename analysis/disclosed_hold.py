"""Compare one five-session hold to daily re-entry over identical dates."""
from datetime import timedelta
from math import prod
from pathlib import Path
from statistics import mean
from analysis.disclosed_baseline import BASE, prior, q, stamp
from analysis.disclosed_costs import components, paired_costs


def mid_growth(raw):
    def price(key):
        row = raw[key]["SPY"]
        return (row["bp"]+row["ap"])/2
    return price("last")/price("first")


def window(days):
    dates = [d["day"]["date"] for d in days]
    if len(days)!=5 or dates!=sorted(set(dates)):
        raise ValueError("Expected five ordered sessions")
    raw = dict(first=days[0]["raw"]["first"],last=days[-1]["raw"]["last"])
    def costs(start,end,quotes):
        return components(quotes,stamp(start,"open")+timedelta(minutes=7),
                          stamp(end,"close")-timedelta(seconds=5))
    held = costs(days[0]["day"],days[-1]["day"],raw)
    daily = [costs(d["day"],d["day"],d["raw"]) for d in days]
    if held is None or None in daily:
        return None
    net = paired_costs(held,raw)
    def growth(include_costs):
        return prod(mid_growth(d["raw"])+(p["stocks"]+p["cash"]+
                    (p["fees"]+p["spread"] if include_costs else 0))/100
                    for d,p in zip(days,daily))
    spy = mid_growth(raw)
    gross_daily = 100*(growth(False)-spy)
    daily_gap = 100*(growth(True)-spy)
    return dict(hold=net["original"],matched=net["matched"],daily=daily_gap,
                saved=gross_daily-daily_gap-net["drag"],exposure=net["gross"]-gross_daily)


def run(root):
    days = [q.load(root/BASE/(r["date"]+".json")) for r in prior(root)]
    results = [window(days[i:i+5]) for i in range(len(days)-4)]
    for group in (results,results[::5]):
        rows = [r for r in group if r is not None]
        print(len(rows),len(group))
        if rows:
            print({k:round(mean(r[k] for r in rows),4) for k in rows[0]})
            print("beat mid, traded, daily",sum(r["hold"]>0 for r in rows),
                  sum(r["matched"]>0 for r in rows),sum(r["hold"]>r["daily"] for r in rows))




DATES = ("2026-12-29","2026-12-30","2026-12-31","2027-01-04","2027-01-05")
DUE = q.parse_timestamp("2027-01-05T21:16Z")
OUT = q.OUT.parent/"five-sessions.json"


def forward(root,write=False):
    if q.utc_now()<DUE:
        return dict(status="pending")
    if q.report(root)["status"]!="measured":
        return dict(status="missing first session")
    first = q.load(root/q.OUT)["raw"]
    days = [dict(date=d,open="09:30",close="16:00") for d in DATES]
    path = root/OUT
    if not path.exists():
        if not write:
            return dict(status="awaiting quotes")
        broker,market = q.clients()
        checked = q.checked_time(broker)
        calendar = broker.calendar(DATES[0],DATES[-1])
        if (checked<DUE or market.feed!="sip" or
                [{k:d[k] for k in days[0]} for d in calendar]!=days):
            raise ValueError("Unexpected quote window")
        quotes = [first]
        for day in days[1:]:
            quotes.append(dict(first=q.latest(market,stamp(day,"open")+timedelta(minutes=7),q.NAMES),
                               last=q.latest(market,stamp(day,"close")-timedelta(seconds=5),q.NAMES)))
        q.publish(path,dict(days=days,checked=checked.isoformat(),quotes=quotes,pin=q.PIN))
    saved = q.load(path)
    if (saved["days"]!=days or saved["pin"]!=q.PIN or len(saved["quotes"])!=5 or
            saved["quotes"][0]!=first or not DUE<=q.parse_timestamp(saved["checked"])<=q.utc_now()):
        raise ValueError("Changed five-session evidence")
    result = window([dict(day=d,raw=r) for d,r in zip(days,saved["quotes"])])
    return dict(status="measured",**result) if result else dict(status="unmeasured")


def watch():
    from time import sleep
    while q.utc_now()<q.parse_timestamp("2027-01-12T21:16Z"):
        try:
            row = forward(Path.cwd(),True)
            print(q.utc_now(),row,flush=True)
            if row["status"] in ("measured","unmeasured"):
                return
        except Exception as exc:
            print(q.utc_now(),type(exc).__name__,flush=True)
        sleep(max(300,min(3600,(DUE-q.utc_now()).total_seconds())))


if __name__=="__main__":
    import sys
    if "--watch" in sys.argv:
        watch()
    else:
        run(Path.cwd())
