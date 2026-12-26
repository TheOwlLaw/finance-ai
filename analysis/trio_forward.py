"""Read-only prospective comparison. Never submit trades."""
from datetime import datetime, timedelta
from finance_ai.strategy_experiment import NY
from finance_ai.afternoon_breadth import load
import json
from pathlib import Path

from analysis.trio_comparison import hold, TRIO
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import normalize_bars, digest
from finance_ai.timeutils import parse_timestamp, utc_now

PIN = "f349ca88a0d4aeb2962a02b01e802796a261e1ddf2a2fa1bbbdb7b13f17a8c4b"


def registration():
    plan = json.loads(Path(__file__).with_name("trio_registration.json").read_bytes())
    if digest(plan)!=PIN or tuple(plan["symbols"])!=TRIO or len(plan["calendar"])!=63:
        raise ValueError("Registration mismatch")
    return plan


def check(publish=None, root=None):
    plan = registration()
    days = plan["calendar"]
    broker, market = clients()
    calendar = broker.calendar(days[0],days[-1])
    now = parse_timestamp(broker.clock()["timestamp"])
    if ([d["date"] for d in calendar]!=days or market.feed!="sip" or
            abs((now-utc_now()).total_seconds())>30 or
            parse_timestamp(plan["registered"])>=stamp(calendar[0],"open")):
        raise ValueError("Invalid clock, calendar or feed")
    completed = [d for d in calendar if now >= stamp(d,"close")+timedelta(minutes=16)]
    n = len(completed)
    if not n:
        return dict(status="pending", first=days[0], last=days[-1])
    raw = market.daily_bars_batch(TRIO,days[0],stamp(completed[-1],"close").isoformat())
    record = dict(pin=PIN, checked=now.isoformat(), raw=raw, through=days[n-1])
    result = validate(record, plan, now)
    if publish:
        path = root/"research_runs/trio-forward"/(days[n-1]+".json")
        publish(path,record)
        return validate(load(path), plan, utc_now(), days[n-1])
    return result


def due(day):
    return datetime.fromisoformat(day+"T16:16:00").replace(tzinfo=NY)


def validate(record, plan, now, expected=None):
    days = plan["calendar"]
    n = days.index(record["through"])+1
    if (record["pin"] != PIN or (expected and expected != record["through"]) or
            not due(record["through"]) <= parse_timestamp(record["checked"]) <= now):
        raise ValueError("Unexpected score identity or timing")
    dates, bars = normalize_bars(record["raw"],TRIO,"SPY")
    if dates!=days[:n]:
        raise ValueError("Incomplete prices")
    basket = 100*hold(dates,bars,TRIO,plan["bps"])[0]
    spy = 100*hold(dates,bars,["SPY"],plan["bps"])[0]
    gap = basket-spy
    contributions = {s:(100*hold(dates,bars,[s],plan["bps"])[0]-spy)/len(TRIO)
                     for s in TRIO if s != "SPY"}
    if abs(sum(contributions.values())-gap)>1e-8:
        raise ValueError("Contribution mismatch")
    return dict(status="complete" if n==63 else "interim", sessions=n, through=dates[-1],
                contributions_pp=contributions, basket_pct=basket, spy_pct=spy, gap_pp=gap, beat=gap>1e-10 if n==63 else None)


def snapshot(root, now, publish=None):
    plan = registration()
    completed = [d for d in plan["calendar"] if due(d) <= now]
    folder = root/"research_runs/trio-forward"
    for day in reversed(completed):
        path = folder/(day+".json")
        if path.exists():
            result = validate(load(path),plan,now,day)
            if day == completed[-1]:
                return result
            if not publish:
                return dict(result,status="stale")
            break
    if completed and publish:
        return check(publish,root)
    return dict(status="awaiting prices" if completed else "pending")


if __name__ == "__main__":
    print(check())
