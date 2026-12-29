"""Three prospective 21-session selections. No order submission."""
from collections import Counter
from datetime import timedelta
import json
from pathlib import Path
import sys
from time import sleep
from analysis.selector_votes import calls, votes, plurality, simulate
from analysis.trio_forward import clients, due, normalize_bars, digest, parse_timestamp, utc_now, load
from analysis.forecast_watch import publish
from finance_ai.strategy_experiment import choose_target

ROOT = Path("research_runs/selector-forward-v1")
CAL = "27a8dd757e9c39cc7bbdbc6dbd1352ffee294012453f16d3b6d8ed442e412a2a"
PLAN = "3e8fbe6baef818149e530f6da902e3eaa2b7c3dfc485407ecf09257be03de072"


def inputs(root):
    days = json.loads((root/"analysis/selector_calendar.json").read_bytes())
    plan = json.loads((root/"config/paper_trial_v1.json").read_bytes())
    if digest(days)!=CAL or digest(plan)!=PLAN:
        raise ValueError("Changed study")
    return days,plan["strategy"]


def forecast(days,bars,strategy):
    if len(days)!=399 or days!=sorted(set(days)):
        raise ValueError("Expected 399 sessions")
    picks = dict(calls(days,bars,strategy))
    ballot = [v for _,v in votes(list(picks),bars,picks,21,10)]
    if len(ballot)!=21:
        raise ValueError("Incomplete vote")
    rule = plurality(ballot)
    momentum = choose_target({s:[bars[s][d]["c"] for d in days[-127:]] for s in strategy["symbols"]},strategy)
    return dict(counts=dict(Counter(ballot)),rule=rule,target=momentum if rule=="Momentum" else rule,
                momentum=momentum)


def read_bars(raw,expected,strategy):
    dates,bars = normalize_bars(raw,strategy["symbols"],"SPY")
    if dates!=expected or any(sorted(bars[s])!=expected for s in strategy["symbols"]):
        raise ValueError("Incomplete prices")
    return bars


def check(root,now,write=False):
    dates,strategy = inputs(root)
    rows = []
    # Prioritize a time-limited registration over recovering an older outcome.
    for i in (441,420,399):
        days = dates[i-399:i]
        start = dates[i]
        deadline = due(start).replace(hour=9,minute=30)
        path = root/ROOT/(start+".json")
        if write and not path.exists() and due(days[-1])<=now<deadline:
            broker,market = clients()
            raw = market.daily_bars_batch(strategy["symbols"],days[0],due(days[-1]).isoformat())
            call = forecast(days,read_bars(raw,days,strategy),strategy)
            stamp = parse_timestamp(broker.clock()["timestamp"])
            if (market.feed!="sip" or abs((utc_now()-stamp).total_seconds())>30 or
                    not due(days[-1])<=stamp<deadline or utc_now()>=deadline):
                raise ValueError("Late or unverified registration")
            publish(path,dict(start=start,checked=stamp.isoformat(),raw=raw,call=call))
            now = utc_now()
        row = dict(start=start,end=dates[i+20],status="missed" if now>=deadline else "pending")
        if path.exists():
            record = load(path)
            checked = parse_timestamp(record["checked"])
            if (record["start"]!=start or not due(days[-1])<=checked<deadline or checked>now or
                    record["call"]!=forecast(days,read_bars(record["raw"],days,strategy),strategy)):
                raise ValueError("Invalid frozen selection")
            row.update(status="recorded",**record["call"])
            result = path.with_suffix(".result.json")
            end = row["end"]
            window = dates[i:i+21]
            if write and now>=due(end) and not result.exists():
                broker,market = clients()
                raw = market.daily_bars_batch(strategy["symbols"],dates[399],due(end).isoformat())
                read_bars(raw,dates[399:i+21],strategy)
                stamp = parse_timestamp(broker.clock()["timestamp"])
                if market.feed!="sip" or stamp<due(end) or abs((utc_now()-stamp).total_seconds())>30:
                    raise ValueError("Unverified outcome")
                publish(result,dict(source=digest(record),checked=stamp.isoformat(),raw=raw))
                now = utc_now()
            if result.exists():
                saved = load(result)
                if saved["source"]!=digest(record) or not due(end)<=parse_timestamp(saved["checked"])<=now:
                    raise ValueError("Invalid outcome date or source")
                bars = read_bars(saved["raw"],dates[399:i+21],strategy)
                def net(symbol):
                    return simulate(window,bars,{start:(symbol,False)},10)["base"]["net"]
                value = net(row["target"])
                row.update(status="scored",net=100*value,vs_spy=100*(value-net("SPY")),
                           vs_qqq=100*(value-net("QQQ")),vs_momentum=100*(value-net(row["momentum"])))
            elif now>=due(end):
                row["status"] = "awaiting prices"
        rows.append(row)
    return rows[::-1]


def continuous(days,bars,rows):
    """Mark a single account on one adjusted price vintage through the latest scored close."""
    if (not rows or len(days)!=21*len(rows) or days!=sorted(set(days)) or
            any(r["status"]!="scored" or r["start"]!=days[21*j] or r["end"]!=days[21*j+20]
                for j,r in enumerate(rows))):
        raise ValueError("Missing or mismatched period")
    books = {}
    for name,key in (("Selector","target"),("SPY",None),("QQQ",None),("Momentum","momentum")):
        schedule = {r["start"]:(r[key] if key else name,False) for r in rows}
        books[name] = simulate(days,bars,schedule,10)["base"]
    return books


def progress(root,now):
    rows = check(root,now)
    count = 0
    for row in rows:
        if row["status"]!="scored":
            break
        count += 1
    if not count:
        return rows,None
    dates,strategy = inputs(root)
    days = dates[399:399+21*count]
    path = root/ROOT/(rows[count-1]["start"]+".result.json")
    bars = read_bars(load(path)["raw"],days,strategy)
    return rows,continuous(days,bars,rows[:count])


if __name__=="__main__":
    while True:
        try:
            rows = check(Path.cwd(),utc_now(),True)
            print(utc_now(),rows,flush=True)
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now(),type(exc).__name__,flush=True)
        if "--watch" not in sys.argv or utc_now()>=due("2027-03-31")+timedelta(days=2):
            break
        sleep(900)
