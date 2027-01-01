"""Cross observed worker timing with historical paired quote screens."""
from collections import Counter
from datetime import datetime, timedelta
import argparse
import json
from pathlib import Path
from statistics import median

from analysis.dbc_seconds import ROOT, NY, load, read, parse_timestamp, sample, combine
from analysis.trial_latency import measure


def schedules(checks, seconds):
    if not checks or checks != sorted(checks) or seconds <= 0:
        raise ValueError("Expected ordered checks and positive window")
    groups = [[checks[0]]]
    for a,b in zip(checks, checks[1:]):
        if (b-a).total_seconds() >= seconds:
            groups.append([])
        groups[-1].append(b)
    for group in groups:
        start = group[0]
        while start+timedelta(seconds=seconds) <= group[-1]:
            yield tuple(int((t-start).total_seconds()) for t in group
                        if 0 <= (t-start).total_seconds() < seconds)
            start += timedelta(minutes=1)


def replay(flags, windows):
    counts = Counter()
    waits = []
    for offsets in windows:
        for i, offset in enumerate(offsets):
            if offset < len(flags) and flags[offset] == "pass":
                waits.append(offset)
                counts["retry" if i else "first"] += 1
                break
        else:
            counts["miss"] += 1
    return counts, waits


def sequential(flags,control,windows,lag):
    """Screen the second quote after the first eligible pair, never re-enter DBC."""
    if lag<0 or len(flags)!=len(control):
        raise ValueError("Invalid quote timing")
    counts = Counter()
    for offsets in windows:
        if list(offsets)!=sorted(set(offsets)) or any(t<0 for t in offsets):
            raise ValueError("Invalid poll sequence")
        first = next((t for t in offsets if t<len(flags) and flags[t]=="pass"),None)
        if first is None:
            counts["no_pair"] += 1
            continue
        check = first+lag
        if check>=len(control):
            counts["too_late"] += 1
        elif isinstance(control[check],datetime):
            counts["ready"] += 1
        elif any(check<t<len(control) and isinstance(control[t],datetime) for t in offsets):
            counts["control_retry"] += 1
        else:
            counts["control_unavailable"] += 1
    return counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--through", help="UTC timestamp of last included worker check")
    parser.add_argument("--include-dec28",action="store_true",help="Include the next archived quote session")
    parser.add_argument("--healthy",action="store_true",help="Keep only healthy premarket cycles, including empty windows")
    args = parser.parse_args()
    record = json.loads(Path("logs/goal-paper-session.json").read_text(encoding="utf-8-sig"))
    with Path(record["stderr"]).open(encoding="utf-8-sig", errors="replace") as stream:
        _, checks, _, _ = measure(stream)
    if args.healthy:
        from analysis.entry_availability import aligned, healthy_windows
        checks,healthy = aligned(record,parse_timestamp(args.through) if args.through else None)
    if args.through:
        end = parse_timestamp(args.through)
        if end not in checks:
            raise ValueError("Requested check unavailable in current worker log")
        checks = [t for t in checks if t <= end]
    plan = read("config/paper_trial_v1.json")
    seconds = 60*(plan["entry_window_end_minutes_after_open"]-plan["entry_window_start_minutes_after_open"])
    if args.healthy:
        windows = list(healthy_windows(checks,healthy[:len(checks)],seconds))
        print("healthy",sum(healthy[:len(checks)]),"empty windows",windows.count(()))
    else:
        windows = list(schedules(checks, seconds))
    print("checks",len(checks),checks[-1],"windows",len(windows),"interruptions",
          sum((b-a).total_seconds() >= seconds for a,b in zip(checks,checks[1:])))
    age = plan["max_quote_age_seconds"]
    delay = 5
    total, waits = Counter(), []
    second = {lag:Counter() for lag in (5,30,90)}
    last_day = "2026-12-28" if args.include_dec28 else "2026-12-24"
    for path in sorted((ROOT/"iex").glob("2026-12-*.json")):
        if not "2026-12-14" <= path.stem <= last_day:
            continue
        start = datetime.fromisoformat(path.stem+"T09:30").replace(tzinfo=NY)
        start += timedelta(minutes=plan["entry_window_start_minutes_after_open"])
        streams = []
        for source in (path, path.with_name("SPY-"+path.name)):
            data = load(source)
            q = data["query"]
            if (q["feed"] != "iex" or parse_timestamp(q["start"]) != start-timedelta(seconds=age)
                    or parse_timestamp(q["end"]) != start+timedelta(seconds=seconds)):
                raise ValueError("Archive mismatch")
            streams.append(list(sample(data["quotes"],start,seconds-delay,age-delay,plan["max_spread_bps"])))
        flags = list(combine(*streams,plan["max_mark_skew_seconds"]))
        counts, offsets = replay(flags,windows)
        print(path.stem,flags.count("pass"),counts)
        for lag in second:
            second[lag].update(sequential(flags,streams[1],windows,lag))
        total.update(counts)
        waits.extend(offsets)
    print("Second SPY check",second)
    print(total, "median and maximum wait", (median(waits),max(waits)) if waits else None)


if __name__ == "__main__":
    main()
