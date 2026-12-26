"""Read-only prospective comparison. Never submit trades."""
from datetime import timedelta
import json
from pathlib import Path

from analysis.trio_comparison import hold, TRIO
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import normalize_bars, digest
from finance_ai.timeutils import parse_timestamp, utc_now

PIN = "f349ca88a0d4aeb2962a02b01e802796a261e1ddf2a2fa1bbbdb7b13f17a8c4b"


def check():
    plan = json.loads(Path(__file__).with_name("trio_registration.json").read_bytes())
    if digest(plan)!=PIN or tuple(plan["symbols"])!=TRIO or len(plan["calendar"])!=63:
        raise ValueError("Registration mismatch")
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
    dates, bars = normalize_bars(raw,TRIO,"SPY")
    if dates!=days[:n]:
        raise ValueError("Incomplete prices")
    gap = 100*(hold(dates,bars,TRIO,plan["bps"])[0]-hold(dates,bars,["SPY"],plan["bps"])[0])
    return dict(status="complete" if n==63 else "interim", sessions=n, through=dates[-1],
                gap_pp=gap, beat=gap>1e-10 if n==63 else None)


if __name__ == "__main__":
    print(check())
