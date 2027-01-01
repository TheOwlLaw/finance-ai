"""Read-only test of whether chip export coverage weakens sector momentum."""
from datetime import timedelta
from math import prod
from analysis import chip_daily as daily
from analysis.praise_peers import LIMITS
from finance_ai.inventory_quotes import boundary, MissingQuote
from finance_ai.insider_experiment import daily_prices
from finance_ai.trial_qqq import midpoint

ROOT = daily.Path("research_runs/chip-rotation-v1")
FUNDS = ("SOXX","SPY")


def targets(call):
    if call["group"] not in ("headline","no hit"):
        raise ValueError("Unusable search")
    def growth(s):
        bars = daily_prices(call["baseline"][s])
        return bars[call["days"][-1]]["c"]/bars[call["days"][0]]["o"]
    trend = "SOXX" if growth("SOXX")>growth("SPY") else "SPY"
    return ("SPY" if call["group"]=="headline" else trend),trend


def times(day):
    return daily.stamp(day,"open")+timedelta(minutes=5),daily.stamp(day,"close")-timedelta(seconds=5)


def score(call,record,now):
    entry,exit_at = times(call["day"])
    if (record["pin"]!=daily.digest(call) or not daily.parse_timestamp(call["registered"])<entry
            or not exit_at+timedelta(minutes=16,seconds=5)<=daily.parse_timestamp(record["checked"])<=now):
        raise ValueError("Invalid rotation evidence")
    if record["quotes"] is None:
        return None
    first,last = record["quotes"]
    for batch,at in ((first,entry),(last,exit_at)):
        stamps = []
        for s in FUNDS:
            midpoint(batch[s],at,dict(max_quote_age_seconds=LIMITS["max_age_seconds"],
                                     max_spread_bps=LIMITS["max_spread_bps"]))
            stamps.append(daily.parse_timestamp(batch[s]["time"]))
        if (max(stamps)-min(stamps)).total_seconds()>LIMITS["max_skew_seconds"]:
            raise ValueError("Misaligned sector quotes")
    target,trend = targets(call)
    factors = {s:last[s]["bid"]/first[s]["ask"]*9990/10010 for s in FUNDS}
    return dict(strategy=factors[target],trend=factors[trend],spy=factors["SPY"],changed=target!=trend)


def summarize(rows):
    returns = {k:100*(prod(r[k] for r in rows)-1) for k in ("strategy","trend","spy")}
    return dict(returns,measured=len(rows),changed=sum(r["changed"] for r in rows)) if rows else None


def report(root,market=None):
    now = daily.utc_now()
    calendar = daily.load(root/daily.ROOT/"calendar.json")
    rows,missing,pending = [],0,0
    for i,day in enumerate(calendar):
        date = day["date"]
        path = root/daily.ROOT/(date+".json")
        if not daily.FIRST<=date<=daily.LAST or day["close"]!="16:00" or not path.exists():
            continue
        call = daily.load(path)
        daily.verify(call,day,[d["date"] for d in calendar[i-20:i]])
        if call["group"]=="unusable":
            continue
        archive = root/ROOT/(date+".json")
        if market is not None and not archive.exists() and now>=daily.stamp(day,"close")+timedelta(minutes=16):
            if market.feed!="sip":
                raise ValueError("Expected SIP")
            try:
                quotes = [boundary(market,t,LIMITS,FUNDS) for t in times(day)]
            except MissingQuote:
                quotes = None
            daily.publish(archive,dict(pin=daily.digest(call),checked=now.isoformat(),quotes=quotes))
        if not archive.exists():
            pending += 1
            continue
        row = score(call,daily.load(archive),now)
        if row is None:
            missing += 1
        else:
            rows.append(row)
    return dict(results=summarize(rows),missing=missing,pending=pending)
