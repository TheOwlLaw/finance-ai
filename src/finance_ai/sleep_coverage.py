"""Compare Windows sleep intervals with exchange hours, without storing power logs."""
from collections import Counter
from datetime import timedelta
import json
from pathlib import Path
import sys

from .form4_forward import clients
from .leadership_forward import stamp
from .strategy_experiment import NY
from .timeutils import parse_timestamp, utc_now


def coverage(start, end, spans):
    if end <= start:
        raise ValueError('Empty window')
    cursor = start
    blocked = timedelta()
    for left, right in sorted(spans):
        if right <= left:
            raise ValueError('Invalid power interval')
        lo, hi = max(left, cursor), min(right, end)
        if hi > lo:
            blocked += hi-lo
            cursor = hi
    if blocked == end-start:
        return 'fully_asleep'
    return 'partial_sleep' if blocked else 'no_sleep_recorded'


def summarize(days, spans, plan):
    if not days or [d['date'] for d in days] != sorted({d['date'] for d in days}):
        raise ValueError('Calendar mismatch')
    if not spans or min(a for a,b in spans) > stamp(days[0],'open'):
        raise ValueError('Insufficient sleep history')
    result = {}
    for d in days:
        opened, closed = stamp(d,'open'), stamp(d,'close')
        start, end = [opened+timedelta(minutes=plan['entry_window_'+key+'_minutes_after_open'])
                      for key in ('start','end')]
        if not opened <= start < end <= closed:
            raise ValueError('Outside session')
        result[d['date']] = dict(trial=coverage(start,end,spans),
                                 midday=coverage(opened+timedelta(minutes=150),
                                                 opened+timedelta(minutes=150)+(end-start), spans),
                                 near_close=coverage(closed-timedelta(minutes=15),closed-timedelta(minutes=5),spans))
    return result


def trial_checks(paths, *, all_stages=False):
    checks = set()
    for path in paths:
        with path.open(encoding="utf-8-sig", errors="replace") as stream:
            for line in stream:
                try:
                    row = json.loads(line)
                    if row.get("runtime_stage") == "prospective_trial" or (all_stages and row.get("runtime_stage")):
                        t = parse_timestamp(row["observed_at"])
                        if t and t.tzinfo:
                            checks.add(t)
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
    return sorted(checks)


def activity_window(stages, start, end):
    """Report observed boundaries only. Log silence cannot establish power state."""
    from bisect import bisect_left
    left, right = bisect_left(stages, start), bisect_left(stages, end)
    if left < right:
        return f"stage starts = {right-left}"
    before = stages[left-1].astimezone(NY).isoformat(timespec="seconds") if left else "unknown"
    after = stages[right].astimezone(NY).isoformat(timespec="seconds") if right < len(stages) else "unknown"
    return f"no stage starts between {before} and {after}"


def entry_audit(days, spans, plan, checks, now, stages=None):
    for day in days:
        start, end = [stamp(day, "open") + timedelta(
            minutes=plan["entry_window_"+key+"_minutes_after_open"]) for key in ("start", "end")]
        if end <= now:
            row = day["date"], coverage(start, end, spans), sum(start <= t < end for t in checks)
            yield row if stages is None else (*row, activity_window(stages, start, end))


def main():
    spans = [(parse_timestamp(a), parse_timestamp(b)) for a,b in json.load(sys.stdin)]
    if any(not a or not b for a,b in spans):
        raise ValueError('Unparseable event')
    now = utc_now().astimezone(NY)
    broker, _ = clients()
    calendar = broker.calendar((now.date()-timedelta(days=60)).isoformat(), now.date().isoformat())
    if "--entries" in sys.argv:
        plan = json.loads(Path("config/paper_trial_v1.json").read_bytes())
        checks = trial_checks(Path("logs").glob("serve-*.err.log"))
        if not checks or not spans:
            raise ValueError("Missing runtime or power evidence")
        stages = trial_checks(Path("logs").glob("serve-*.err.log"), all_stages=True)
        print("Session / recorded sleep / logged trial stage starts / worker activity (Eastern)")
        for row in entry_audit(calendar, spans, plan, checks, now, stages):
            if row[0] >= "2026-12-14":
                print(*row)
        return
    days = [d for d in calendar if stamp(d,'close') <= now][-30:]
    if len(days) != 30:
        raise ValueError('Incomplete calendar')
    rows = summarize(days, spans, json.loads(Path('config/paper_trial_v1.json').read_bytes()))
    print(days[0]['date'], days[-1]['date'])
    for name in ('trial','midday','near_close'):
        print(name, dict(Counter(r[name] for r in rows.values())))
    print('Last three trial windows', [r['trial'] for r in list(rows.values())[-3:]])


if __name__ == '__main__':
    main()
