"""Forward replication for 21 new sessions, independent of the discovery day."""
from datetime import timedelta
import json
from statistics import mean

from analysis import late_targets
from finance_ai.afternoon_breadth import load
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import parse_timestamp, utc_now

PIN = "85d0e4edf285676c1963dbbbcc1061d4f85982345178fd68069f9d96a854deb9"


def schedule(root):
    config = json.loads((root/"analysis/late_target_calendar.json").read_bytes())
    plan = json.loads((root/"config/issuer_headline_v2.json").read_bytes())
    if digest(config) != PIN or digest(plan) != config["issuers_hash"]:
        raise ValueError("Study changed")
    days = config["calendar"]
    for prior, day in zip(days,days[1:]):
        cutoff = parse_timestamp(prior["date"]+"T00:00:00Z")+timedelta(days=1)
        yield day, cutoff


def session(folder, day, cutoff, now, publish=None):
    date = day["date"]
    deadline = stamp(day,"open")-timedelta(minutes=15)
    close = stamp(day,"close")
    call = folder/(date+".call.json")
    result = folder/(date+".score.json")
    if now < cutoff:
        return "future", None
    if not call.exists():
        if now >= deadline:
            return "missed", None
        if publish is None:
            return "ready", None
        records = late_targets.inputs(cutoff)
        broker, _ = clients()
        checked = parse_timestamp(broker.clock()["timestamp"])
        local = utc_now()
        if abs((local-checked).total_seconds())>30 or not cutoff <= min(local,checked) <= max(local,checked) < deadline:
            raise ValueError("Invalid registration time")
        publish(call,dict(policy=PIN,day=date,records=records,checked=max(local,checked).isoformat()))
        now = max(local,checked)
    data = load(call)
    if (data["policy"] != PIN or data["day"] != date or
            not cutoff <= parse_timestamp(data["checked"]) < deadline or parse_timestamp(data["checked"]) > now):
        raise ValueError("Invalid registration")
    basket = sorted(data["records"])
    if not basket:
        return "no_match", None
    if now < close+timedelta(minutes=16):
        return "pending", None
    if not result.exists():
        if publish is None:
            return "due", None
        broker, market = clients()
        current, = broker.calendar(date,date)
        if any(current[k] != v for k,v in day.items()):
            raise ValueError("Session changed")
        checked = parse_timestamp(broker.clock()["timestamp"])
        if checked < close+timedelta(minutes=16) or abs((utc_now()-checked).total_seconds())>30:
            raise ValueError("Invalid outcome time")
        raw = market.daily_bars_batch([*basket,"SPY"], date, close.isoformat())
        score = late_targets.score(raw,basket,date)
        publish(result,dict(call=digest(data),checked=checked.isoformat(),raw=raw,score=score))
        now = max(checked,utc_now())
    saved = load(result)
    if (saved["call"] != digest(data) or not close+timedelta(minutes=16) <= parse_timestamp(saved["checked"]) <= now
            or saved["score"] != late_targets.score(saved["raw"],basket,date)):
        raise ValueError("Invalid measurement")
    return "scored", saved["score"]["net_excess_pp"]


def report(root, publish=None):
    counts, gaps = {}, []
    for day, cutoff in schedule(root):
        try:
            status, gap = session(root/"research_runs/late-targets-v1",day,cutoff,utc_now(),publish)
        except Exception as exc:
            status, gap = "error_"+type(exc).__name__, None
        counts[status] = counts.get(status,0)+1
        if gap is not None:
            gaps.append(gap)
    return dict(counts=counts, wins=sum(g>1e-10 for g in gaps),
                mean_pp=mean(gaps) if gaps else None)
