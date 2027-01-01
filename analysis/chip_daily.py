"""Pre-open chip-policy attention vs matched no-hit sessions. No orders."""
from datetime import timedelta
from pathlib import Path
from statistics import median
from analysis.chip_sector import QUERY, classify, fetch, screen
from analysis.sector_event import SYMBOLS, gaps, stamp, load, digest, parse_timestamp, utc_now
from analysis.forecast_watch import publish

ROOT = Path("research_runs/chip-daily-v1")
FIRST,LAST = "2026-12-30","2027-01-28"


def window(day):
    start = stamp(day,"open")
    return start-timedelta(minutes=45),start-timedelta(minutes=15)


def bucket(report):
    info = screen(report)
    if not report["scanned"] or info["invalid"]:
        return "unusable"
    return "headline" if info["fresh_titles"] else "no hit"


def verify(call,day,days):
    from analysis.chip_rotation import targets
    start,end = window(day)
    if (call["day"]!=day or call["days"]!=days or len(days)!=20 or days!=sorted(set(days))
            or days[-1]>=day["date"] or not FIRST<=day["date"]<=LAST
            or not start<=parse_timestamp(call["report"]["observed"])<=parse_timestamp(call["registered"])<end
            or bucket(call["report"])!=call["group"]
            or (call["group"]!="unusable" and call["targets"]!=list(targets(call)))
            or median(gaps(call["baseline"],days))!=call["threshold"]):
        raise ValueError("Invalid daily chip forecast")


def outcome(call,result,now):
    day = call["day"]
    if (result["pin"]!=digest(call) or not stamp(day,"close")+timedelta(minutes=16)
            <=parse_timestamp(result["checked"])<=now):
        raise ValueError("Unverified daily outcome")
    gap, = gaps(result["bars"],[day["date"]])
    return gap>call["threshold"]


def cycle(root,calendar,market=None):
    now = utc_now()
    counts = {"headline":[0,0],"no hit":[0,0],"missed":0,"pending":0,"unusable":0}
    for i,day in enumerate(calendar):
        date = day["date"]
        if not FIRST<=date<=LAST or day["close"]!="16:00":
            continue
        start,end = window(day)
        if now<start:
            continue
        days = [d["date"] for d in calendar[i-20:i]]
        path = root/ROOT/(date+".json")
        result = root/ROOT/(date+"-score.json")
        if market is not None and market.feed!="sip":
            raise ValueError("Unexpected market feed")
        if market is not None and now<end and not path.exists():
            raw = market.daily_bars_batch(SYMBOLS,days[0],days[-1]+"T23:59:59Z")
            report = fetch(QUERY,classify)
            call = dict(day=day,days=days,baseline=raw,threshold=median(gaps(raw,days)),
                        registered=utc_now().isoformat(),report=report,group=bucket(report))
            if call["group"]!="unusable":
                from analysis.chip_rotation import targets
                call["targets"] = list(targets(call))
            verify(call,day,days)
            publish(path,call)
        if not path.exists():
            counts["missed"] += int(now>=end)
            continue
        call = load(path)
        verify(call,day,days)
        group = call["group"]
        if group=="unusable":
            counts[group] += 1
            continue
        if market is not None and not result.exists() and now>=stamp(day,"close")+timedelta(minutes=16):
            raw = market.daily_bars_batch(SYMBOLS,date,stamp(day,"close").isoformat())
            gaps(raw,[date])
            publish(result,dict(pin=digest(call),bars=raw,checked=now.isoformat()))
        if result.exists():
            hit = outcome(call,load(result),now)
            counts[group][0] += int(hit)
            counts[group][1] += 1
        else:
            counts["pending"] += 1
    return counts


def refresh(root,broker,market):
    path = root/ROOT/"calendar.json"
    if not path.exists():
        calendar = broker.calendar("2026-11-01",LAST)
        if calendar[-1]["date"]!=LAST or [d["date"] for d in calendar]!=sorted({d["date"] for d in calendar}):
            raise ValueError("Unexpected calendar")
        publish(path,calendar)
    return cycle(root,load(path),market)
