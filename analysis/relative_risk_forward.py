"""Matched prospective risk forecasts. No orders or post-open registration."""
from pathlib import Path
from statistics import mean
from analysis.chip_overnight import daily as d, CALENDAR, daily_prices
from analysis.spy_early_risk import feature, index, relative, FUNDS, MIN, report
from analysis.spy_volatility_risk import volatility

ROOT = Path("research_runs/relative-risk-v1")
FIRST = "2026-12-29"
LABELS = ("Historical","Early SPY","Volatility","Combined")


def predict(early,high):
    if type(early)!=bool or type(high)!=bool:
        raise ValueError("Missing inputs")
    return [.25586854460093894,(.22163216090715515,.37874868257162014)[early],
            (.19396907129755833,.34658038320010154)[high],
            ((.18340394671552349,.29369550637156266),
             (.2663654885286562,.4325749368002889))[early][high]]


def inputs(days,day,raw):
    dates = [r["date"] for r in days]
    bars = {s:daily_prices(raw["daily"][s]) for s in FUNDS}
    if any(sorted(b)!=dates for b in bars.values()):
        raise ValueError("Unexpected history")
    early = feature(index(dict(SPY=raw["spy"],DBC=[]))["SPY"],days[-1],day)
    return predict(early,volatility(dates,bars)>=1)


def review(root,market=None):
    calendar = d.load(root/d.ROOT/"calendar.json")
    if d.digest(calendar)!=CALENDAR or (market is not None and market.feed!="sip"):
        raise ValueError("Invalid calendar or feed")
    now = d.utc_now()
    scores,latest,missed,pending = [],None,0,0
    for i,day in reversed(list(enumerate(calendar))):
        date = day["date"]
        if date<FIRST:
            continue
        start,end = d.stamp(day,"open")+5*MIN,d.stamp(day,"close")-10*MIN
        lower,upper = start-189*MIN,start-5*MIN
        if now<lower:
            continue
        days = calendar[i-20:i]
        path = root/ROOT/(date+".json")
        out = root/ROOT/(date+"-score.json")
        if market is not None and not path.exists() and now<upper:
            raw = dict(daily=market.daily_bars_batch(list(FUNDS),days[0]["date"],days[-1]["date"]+"T23:59:59Z"),
                       spy=market.adjusted_minutes_batch(["SPY"],(d.stamp(days[-1],"close")-MIN).isoformat(),
                                                       (start-205*MIN).isoformat())["SPY"])
            probs = inputs(days,day,raw)
            now = d.utc_now()
            if lower<=now<upper:
                d.publish(path,dict(date=date,at=now.isoformat(),raw=raw,p=probs))
        if not path.exists():
            missed += int(now>=upper)
            continue
        call = d.load(path)
        at = d.parse_timestamp(call["at"])
        if call["date"]!=date or not lower<=at<upper or at>now or call["p"]!=inputs(days,day,call["raw"]):
            raise ValueError("Invalid registration")
        latest = latest or call
        due = end+17*MIN
        if date==FIRST:
            if d.digest(call)!="d3f75843a1ebdbf0b7caa0f2bf6950ac1e5778411bf7fa78d55bd2ec710db2e3":
                raise ValueError("Changed opening inputs")
            first = report(root,now)
            if call["p"][:2]!=[first["baseline"],first["p"]]:
                raise ValueError("Opening forecast mismatch")
            if first["status"]!="measured":
                pending += 1
                continue
            event = first["event"]
        else:
            if now<due:
                pending += 1
                continue
            if market is not None and not out.exists():
                raw = market.adjusted_minutes_batch(list(FUNDS),start.isoformat(),(end+MIN).isoformat())
                relative(index(raw),start,end,"o")
                d.publish(out,dict(raw=raw,pin=d.digest(call),at=now.isoformat()))
            if not out.exists():
                pending += 1
                continue
            saved = d.load(out)
            if saved["pin"]!=d.digest(call) or not due<=d.parse_timestamp(saved["at"])<=now:
                raise ValueError("Invalid outcome")
            event = abs(relative(index(saved["raw"]),start,end,"o"))>=1-1e-12
        scores.append([(p-event)**2 for p in call["p"]])
    rows = [] if latest is None else [
        {"Model":name,"Latest probability (%)":round(100*latest["p"][j],2),
         "Mean squared error":mean(s[j] for s in scores) if scores else None}
        for j,name in enumerate(LABELS)]
    return dict(rows=rows,latest=latest and latest["date"],scored=len(scores),missed=missed,pending=pending)
