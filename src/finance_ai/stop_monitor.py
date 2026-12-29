"""Read-only timing and stop context for the paper trial."""
from math import isfinite
from .leadership_forward import stamp
from .strategy_experiment import NY
from .timeutils import parse_timestamp


def monitoring(snapshot, calendar, now):
    report = snapshot["report"]
    if report["status"]!="armed" or not report.get("first_session"):
        return None
    day = now.astimezone(NY).date().isoformat()
    days = [d for d in calendar if d["date"]==day]
    if not days:
        if calendar and calendar[0]["date"]<=day<=calendar[-1]["date"]:
            return None
        raise ValueError("Calendar expired")
    session, = days
    opening, close = stamp(session,"open"), stamp(session,"close")
    if not opening<=now<close:
        return None
    plan = snapshot["plan"]
    floor = plan["initial_cash_each_leg"]-plan["strategy_loss_stop_dollars"]
    marks = snapshot["comparison_marks"]
    times = [parse_timestamp(m["observed_at"]) for m in marks if m["execution_session"]==day]
    if any(not t or not opening<=t<=now for t in times) or times!=sorted(times):
        raise ValueError("Invalid mark sequence")
    latest = times[-1] if times else None
    age = (now-(latest or opening)).total_seconds()
    gaps = [(b-a).total_seconds() for a,b in zip(times,times[1:])]
    current = bool(latest and report["comparison_status"]=="measured"
                   and parse_timestamp(report["latest_mark_at"])==latest
                   and parse_timestamp(marks[-1]["observed_at"])==latest)
    distance = marks[-1]["strategy_equity"]-floor if current else None
    if not isfinite(floor) or (current and not isfinite(distance)):
        raise ValueError("Invalid value")
    blocks = [b for b in snapshot["blocks"] if b["session"]==day and b["status"]=="risk_gate_blocked"]
    return dict(floor=floor,distance=distance,age=age,latest=latest,count=len(times),
                longest=max(gaps,default=None),blocks=blocks,overdue=age>=300)
