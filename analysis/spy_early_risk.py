"""Walk-forward probability of a one-point DBC minus SPY move. No orders."""
from statistics import mean
from analysis.dbc_premarket import ROOT, load, MIN, stamp, index, isfinite, relative, FUNDS


def feature(spy,prior,day):
    close = stamp(prior,"close")-MIN
    if close not in spy:
        return None
    for offset in range(201,211):
        t = stamp(day,"open")-offset*MIN
        if t in spy:
            a,b = (float(spy[k]["c"]) for k in (close,t))
            if not all(isfinite(x) and x>0 for x in (a,b)):
                raise ValueError("Bad SPY print")
            return abs(b/a-1)>=.005-1e-12
    return None


def block(saved):
    days = saved["sessions"]
    if len(days)!=21 or [d["date"] for d in days]!=sorted(set(d["date"] for d in days)):
        raise ValueError("Expected 21 sessions")
    bars = index(saved["data"])
    for prior,day in zip(days,days[1:]):
        flag = feature(bars["SPY"],prior,day)
        start,end = stamp(day,"open")+5*MIN,stamp(day,"close")-10*MIN
        if flag is not None and all(t in bars[s] for s in FUNDS for t in (start,end)):
            yield day["date"],flag,abs(relative(bars,start,end,"o"))>=1-1e-12


def forecast(history,flag):
    baseline = (1+sum(y for _,_,y in history))/(2+len(history))
    group = [y for _,f,y in history if f==flag]
    if not group:
        return baseline,baseline
    return baseline,(sum(group)+20*baseline)/(len(group)+20)


def evaluate(blocks):
    history = []
    for label,rows in blocks:
        if not rows or (history and rows[0][0]<=history[-1][0]):
            raise ValueError("Empty or overlapping blocks")
        if len(history)>=50:
            gains = []
            for date,flag,event in rows:
                base,p = forecast(history,flag)
                gains.append((base-event)**2-(p-event)**2)
            yield label,len(rows),mean(gains)
        history.extend(rows)


def history():
    blocks = []
    for label,folder in (("leader",ROOT),("quarter",ROOT.with_name("dbc-overnight-unselected"))):
        for path in folder.glob("*.json"):
            blocks.append((label,list(block(load(path)))))
    return sorted(blocks,key=lambda b:b[1][0][0])


def register_or_score(root):
    from finance_ai.timeutils import utc_now, parse_timestamp
    from analysis.dbc_daytime import clients
    from analysis.forecast_watch import publish
    path = root/"research_runs/spy-early-risk-v1/call.json"
    broker,market = clients()
    if market.feed!="sip":
        raise ValueError("Expected SIP")
    start = parse_timestamp("2026-12-29T14:35Z")
    end = parse_timestamp("2026-12-29T20:50Z")
    if not path.exists():
        days = broker.calendar("2026-12-28","2026-12-29")
        if [d["date"] for d in days]!=["2026-12-28","2026-12-29"]:
            raise ValueError("Unexpected calendar")
        raw = market.adjusted_minutes_batch(["SPY"],"2026-12-28T20:59:00Z","2026-12-29T11:09:59Z")
        flag = feature(index(dict(SPY=raw["SPY"],DBC=[]))["SPY"],*days)
        blocks = history()
        list(evaluate(blocks))
        rows = [r for _,b in blocks for r in b]
        now = utc_now()
        if flag is None or rows[-1][0]>=days[-1]["date"] or not start-189*MIN<=now<start:
            raise ValueError("Registration unavailable")
        baseline,p = forecast(rows,flag)
        publish(path,dict(days=days,raw=raw,flag=flag,history=list(map(list,rows)),baseline=baseline,p=p,at=now.isoformat()))
    print(report(root,utc_now(),market))


def measure(call,raw,start,end):
    gap = relative(index(raw),start,end,"o")
    event = abs(gap)>=1-1e-12
    return dict(gap=gap,event=event,baseline_error=(call["baseline"]-event)**2,
                model_error=(call["p"]-event)**2)


def report(root,now,market=None):
    from finance_ai.timeutils import parse_timestamp
    from analysis.forecast_watch import publish
    path = root/"research_runs/spy-early-risk-v1/call.json"
    start = parse_timestamp("2026-12-29T14:35Z")
    end = parse_timestamp("2026-12-29T20:50Z")
    from hashlib import sha256
    if sha256(path.read_bytes()).hexdigest()!="35088474ab484057058fa53757b51ff8d37eaddacea7543352250be78108374a":
        raise ValueError("Unexpected December 29 registration")
    call = load(path)
    if (not start-189*MIN<=parse_timestamp(call["at"])<start or
            forecast(call["history"],call["flag"])!=(call["baseline"],call["p"])):
        raise ValueError("Invalid forecast")
    result = dict(p=call["p"],baseline=call["baseline"],at=call["at"])
    due = end+17*MIN
    if now<parse_timestamp(call["at"]):
        raise ValueError("Future forecast")
    if now<due:
        return dict(result,status="pending")
    out = path.with_name("bars.json")
    if not out.exists():
        if market is None:
            return dict(result,status="awaiting quotes")
        if market.feed!="sip":
            raise ValueError("Expected SIP")
        raw = market.adjusted_minutes_batch(list(FUNDS),start.isoformat(),(end+MIN).isoformat())
        measure(call,raw,start,end)
        publish(out,dict(raw=raw,checked=now.isoformat(),registration=call["at"]))
    saved = load(out)
    if saved["registration"]!=call["at"] or not due<=parse_timestamp(saved["checked"])<=now:
        raise ValueError("Unexpected measurement")
    return dict(result,status="measured",**measure(call,saved["raw"],start,end))


def watch():
    from finance_ai.timeutils import utc_now, parse_timestamp
    from time import sleep
    due = parse_timestamp("2026-12-29T21:07Z")
    while utc_now()<due+24*60*MIN:
        if utc_now()<due:
            sleep(300)
            continue
        try:
            register_or_score(ROOT.parent.parent)
            return
        except Exception as exc:
            print(type(exc).__name__,flush=True)
            sleep(300)


if __name__=="__main__":
    import sys
    if "--watch" in sys.argv:
        watch()
        sys.exit()
    blocks = history()
    scores = list(evaluate(blocks))
    for label in ("leader","quarter"):
        rows = [r for k,b in blocks if k==label for r in b]
        print(label,[(len(g),sum(g)) for f in (False,True) for g in [[y for _,x,y in rows if x==f]]])
        group = [(n,g) for k,n,g in scores if k==label]
        print(len(group),sum(g>0 for _,g in group),sum(n*g for n,g in group)/sum(n for n,_ in group))
    for flag in (False,True):
        print(flag,forecast([r for _,b in blocks for r in b],flag))
