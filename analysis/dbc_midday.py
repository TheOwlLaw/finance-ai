"""DBC midday relative move and subsequent afternoon return, research only."""
from statistics import mean
from analysis.dbc_premarket import ROOT, MIN, stamp, index, relative, FUNDS, load
from analysis.delayed_news import clients, utc_now, publish, digest, parse_timestamp
from pathlib import Path

TODAY = "2026-12-29"
DAY = dict(date=TODAY,open="09:30",close="16:00")
OPEN = stamp(DAY,"open")
OUT = ROOT.with_name("dbc-midday-v1")
FOLDERS = (ROOT,ROOT.with_name("dbc-overnight-unselected"))


def matched(bars,start,offset):
    values = []
    for i in range(5):
        t = start+i*MIN
        if all(t in bars[s] and t+offset*MIN in bars[s] for s in FUNDS):
            values.append(relative(bars,t,t+offset*MIN,"o"))
    return mean(values) if len(values)>=3 else None


def sample(folder):
    seen = set()
    for path in sorted(folder.glob("*.json")):
        saved = load(path)
        bars = index(saved["data"])
        for day in saved["sessions"]:
            if day["date"] in seen or day["date"]>=TODAY:
                raise ValueError("Repeated or future date")
            seen.add(day["date"])
            start = stamp(day,"open")
            if stamp(day,"close")-start==390*MIN:
                yield day["date"],matched(bars,start+5*MIN,200),matched(bars,start+240*MIN,140)


def stats(rows,x):
    valid = [(d,y) for d,v,y in rows if v is not None and y is not None and v*x>0]
    if not valid:
        return None
    years = {d[:4] for d,y in valid}
    omit = [mean(y for d,y in valid if d[:4]!=year) for year in years] if len(years)>1 else []
    return dict(count=len(valid),avg=mean(y for d,y in valid),wins=sum(y>0 for d,y in valid),
                omit=[min(omit),max(omit)] if omit else None)


def register():
    broker,market = clients()
    if market.feed!="sip" or not OPEN+226*MIN<=utc_now()<OPEN+240*MIN:
        raise ValueError("Outside observation window")
    data = market.adjusted_minutes_batch(list(FUNDS),(OPEN+5*MIN).isoformat(),(OPEN+209*MIN).isoformat())
    x = matched(index(data),OPEN+5*MIN,200)
    if not x:
        raise ValueError("No qualifying morning")
    history = [list(sample(folder)) for folder in FOLDERS]
    checks = [stats(rows,x) for rows in history]
    if set(d for d,*_ in history[0]) & set(d for d,*_ in history[1]):
        raise ValueError("Overlapping samples")
    pick = decision(checks)
    checked = parse_timestamp(broker.clock()["timestamp"])
    now = utc_now()
    if abs((checked-now).total_seconds())>30 or max(checked,now)>=OPEN+240*MIN:
        raise ValueError("Too late")
    row = dict(checked=checked.isoformat(),recorded=now.isoformat(),signal=x,pick=pick,
               samples=checks,history=digest(history),bars=data)
    publish(OUT/"call.json",row)
    print(digest(row),x,pick,checks,len(set(d for d,*_ in history[0])&set(d for d,*_ in history[1])))


def decision(checks):
    if len(checks)!=2:
        raise ValueError("Expected two samples")
    votes = [1 if r and r["omit"] and r["omit"][0]>0 else -1 if r and r["omit"] and r["omit"][1]<0 else 0 for r in checks]
    return {1:"DBC",-1:"SPY",0:"Abstain"}[votes[0] if votes[0]==votes[1] else 0]

PIN = "3b5bee4ad896c136ba84b5bfa7ce997c29b721871f65f3880f4428abe0d6e28f"
DUE = OPEN+401*MIN


def report(root,market=None):
    call = load(root/OUT/"call.json")
    checked,recorded = [parse_timestamp(call[k]) for k in ("checked","recorded")]
    now = utc_now()
    if (digest(call)!=PIN or decision(call["samples"])!=call["pick"]
            or matched(index(call["bars"]),OPEN+5*MIN,200)!=call["signal"]
            or not all(OPEN+226*MIN<=v<OPEN+240*MIN and v<=now for v in (checked,recorded))):
        raise ValueError("Invalid midday decision")
    result = {k:call[k] for k in ("signal","samples","pick","recorded")}
    path = root/OUT/"afternoon.json"
    if now<DUE or (market is None and not path.exists()):
        return dict(result,status="pending")
    if not path.exists():
        if market.feed!="sip":
            raise ValueError("Wrong feed")
        bars = market.adjusted_minutes_batch(list(FUNDS),(OPEN+240*MIN).isoformat(),(OPEN+384*MIN).isoformat())
        publish(path,dict(pin=PIN,checked=utc_now().isoformat(),bars=bars))
    saved = load(path)
    if saved["pin"]!=PIN or not DUE<=parse_timestamp(saved["checked"])<=utc_now():
        raise ValueError("Changed afternoon")
    gap = matched(index(saved["bars"]),OPEN+240*MIN,140)
    return dict(result,status="incomplete" if gap is None else "observed",gap=gap)


if __name__=="__main__":
    from time import sleep
    while utc_now()<DUE+1440*MIN:
        try:
            now = utc_now()
            row = report(Path.cwd(),clients()[1] if now>=DUE else None)
            print(now,row,flush=True)
            if row["status"]!="pending":
                break
            sleep(max(1,min(900,(DUE-utc_now()).total_seconds())))
        except Exception as exc:
            print(type(exc).__name__,flush=True)
            sleep(120)
