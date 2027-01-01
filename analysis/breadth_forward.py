"""Prospective breadth veto, research only."""
from time import sleep
from math import prod
from datetime import timedelta
from pathlib import Path

from analysis.commodity_forward import (clients, choose_target, digest, normalize_bars,
    parse_timestamp, stamp, utc_now, load)
from analysis.forecast_watch import publish

PIN = "f60f8b28f02d225b8d9a8141acea88d6ff78b718c3dedd8379355346f430e7ca"
ROOT = Path("research_runs/breadth-forward-v1")


def decide(reg, days, bars):
    strategy = reg["strategy"]
    base = choose_target({s:[bars[s][d]["c"] for d in days] for s in strategy["symbols"]},strategy)
    count = sum(bars[s][days[-1]]["c"] > bars[s][days[-6]]["c"] for s in reg["peers"])
    return dict(rotation=base, filtered="SPY" if base=="DBC" and count<3 else base,
                benchmark="SPY", positive=count)


def score(rows, fee):
    wealth = dict(rotation=1., filtered=1., benchmark=1.)
    cost = fee/10000
    for pick, ratios in rows:
        for key in wealth:
            symbol = pick[key]
            if symbol is not None and symbol != "CASH":
                wealth[key] *= ratios[symbol]*(1-cost)/(1+cost)
    # Secondary comparison only. The registered pass criterion uses benchmark.
    if rows:
        wealth["SPY held"] = prod(ratios["SPY"] for _,ratios in rows)*(1-cost)/(1+cost)
    return {key:100*(value-1) for key,value in wealth.items()}


def evidence(root, name, calendar, names, now, online, deadline=None, *, folder=ROOT, pin=PIN):
    due = stamp(calendar[-1],"close")+timedelta(minutes=20)
    path = root/folder/(name+".json")
    if now<due:
        return None
    if not path.exists():
        if not online or (deadline and now>=deadline):
            return None
        broker, market = clients()
        if market.feed!="sip":
            raise ValueError("Wrong feed")
        raw = market.daily_bars_batch(names,calendar[0]["date"],stamp(calendar[-1],"close").isoformat())
        check = parse_timestamp(broker.clock()["timestamp"])
        observed = utc_now()
        if abs((observed-check).total_seconds())>30 or (deadline and max(observed,check)>=deadline):
            raise ValueError("Clock or deadline mismatch")
        record = dict(pin=pin,name=name,observed=observed.isoformat(),raw=raw)
        now = observed
    else:
        record = load(path)
    seen = parse_timestamp(record["observed"])
    if (record["pin"]!=pin or record["name"]!=name or not due<=seen<=now or
            (deadline and seen>=deadline)):
        raise ValueError("Invalid observation")
    days,bars = normalize_bars(record["raw"],names,"SPY")
    if days!=[d["date"] for d in calendar] or any(sorted(bars[s])!=days for s in names):
        raise ValueError("Incomplete prices")
    if online and not path.exists():
        publish(path,record)
    return days,bars


def report(root,online=False):
    reg = load(Path(__file__).with_name("breadth_registration.json"))
    if digest(reg)!=PIN:
        raise ValueError("Changed registration")
    cal = reg["calendar"]
    names = sorted(set(reg["strategy"]["symbols"]+reg["peers"]))
    rows, calls = [], []
    status = "tracking"
    for i in (127,148,169):
        now = utc_now()
        deadline = stamp(cal[i],"open")
        data = evidence(root,str(i),cal[i-127:i],names,now,online,deadline)
        if not data:
            status = "missed" if now>=deadline else "awaiting decision"
            break
        pick = decide(reg,*data)
        calls.append(dict(entry=cal[i]["date"],exit=cal[i+21]["date"],**pick))
    for i, pick in zip((127,148,169),calls):
        result = evidence(root,"exit-"+str(i),cal[i:i+22],names,utc_now(),online)
        if not result:
            break
        dates,bars = result
        rows.append((pick,{s:bars[s][dates[-1]]["o"]/bars[s][dates[0]]["o"] for s in names}))
    scores = {str(f):score(rows,f) for f in (10,30)} if rows else {}
    if len(rows)==3:
        veto = any(p["rotation"]!=p["filtered"] for p in calls)
        win = all(x["filtered"]>max(x["rotation"],x["benchmark"]) for x in scores.values())
        status = "passed" if veto and win else "failed" if veto else "no veto"
    from analysis.breadth_turnover import held
    turnover = {str(f):held(rows,f) for f in (10,30)} if rows else {}
    return dict(status=status,completed=len(rows),calls=calls,scores=scores,turnover=turnover)


if __name__=="__main__":
    while True:
        try:
            result = report(Path.cwd(),True)
            print(utc_now(),result,flush=True)
            if result["status"] in ("missed","passed","failed","no veto"):
                publish(ROOT/"finished.json",dict(pin=PIN,result=result))
                break
        except Exception as exc:
            print(utc_now(),type(exc).__name__,flush=True)
        sleep(600)
