"""Stress the entry window with actual worker pauses. Never assume a quote or fill."""
from bisect import bisect_left
from datetime import timedelta
from pathlib import Path
import json
from analysis.trial_latency import measure


def availability(checks,healthy,seconds=600):
    if (not checks or checks!=sorted(set(checks)) or len(checks)!=len(healthy)
            or seconds<=0 or checks[-1]-checks[0]<timedelta(seconds=seconds)):
        raise ValueError("Insufficient or misaligned cycles")
    good = [t for t,ok in zip(checks,healthy) if ok]
    edges = [checks[0],*good,checks[-1]]
    gaps = [(b-a).total_seconds() for a,b in zip(edges,edges[1:])]
    # For a half-open window the minimum occurs at the beginning of
    # observation or immediately after a healthy check drops out.
    starts = [checks[0]]+[t+timedelta(microseconds=1) for t in good]
    span = timedelta(seconds=seconds)
    minimum = min(bisect_left(good,t+span)-bisect_left(good,t)
                  for t in starts if t+span<=checks[-1])
    return dict(total=len(checks),healthy=len(good),minimum=minimum,max_gap_s=round(max(gaps),2))


def aligned(session,through=None):
    with Path(session["stderr"]).open(encoding="utf-8-sig",errors="replace") as stream:
        lines = list(stream)
    _,checks,abandoned,_ = measure(lines)
    completed = 0
    for line in lines:
        try:
            stage = json.loads(line)
        except ValueError:
            continue
        if isinstance(stage,dict) and stage.get("runtime_stage")=="cycle_complete":
            completed += 1
    with Path(session["stdout"]).open(encoding="utf-8-sig") as stream:
        records = [json.loads(line) for line in stream if line.strip()]
    if abandoned or len(records)!=completed or len(checks) not in (completed,completed+1):
        raise ValueError("Cycle logs disagree, retry after next completion")
    if through is not None:
        if through not in checks[:completed]:
            raise ValueError("Missing completed cutoff")
        completed = checks.index(through)+1
        records = records[:completed]
    if not records or any(r["prospective_trial"]["status"]!="waiting_market_open" for r in records):
        raise ValueError("Expected a pre-opening sample")
    healthy = [r["paper"]["status"]=="ok" and r["health"]["providers_ok"] is True
               and r["health"]["execution_frozen"] is False for r in records]
    checks = checks[:completed]
    return checks,healthy


def healthy_windows(checks,healthy,seconds):
    """Retain gaps and empty windows on the same one-minute grid as the full log."""
    availability(checks,healthy,seconds)
    start = checks[0]
    span = timedelta(seconds=seconds)
    good = [t for t,ok in zip(checks,healthy) if ok]
    while start+span<=checks[-1]:
        left,right = bisect_left(good,start),bisect_left(good,start+span)
        yield tuple(int((t-start).total_seconds()) for t in good[left:right])
        start += timedelta(minutes=1)


def audit(session):
    checks,healthy = aligned(session)
    completed = len(checks)
    return dict(first=checks[0].isoformat(),last=checks[-1].isoformat(),
                all_checks=availability(checks,[True]*completed),
                healthy_checks=availability(checks,healthy))


if __name__=="__main__":
    print(audit(json.loads(Path("logs/goal-paper-session.json").read_text(encoding="utf-8-sig"))))
