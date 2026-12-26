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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--through", help="UTC timestamp of last included worker check")
    args = parser.parse_args()
    record = json.loads(Path("logs/goal-paper-session.json").read_text(encoding="utf-8-sig"))
    with Path(record["stderr"]).open(encoding="utf-8-sig", errors="replace") as stream:
        _, checks, _, _ = measure(stream)
    if args.through:
        end = parse_timestamp(args.through)
        if end not in checks:
            raise ValueError("Requested check unavailable in current worker log")
        checks = [t for t in checks if t <= end]
    plan = read("config/paper_trial_v1.json")
    seconds = 60*(plan["entry_window_end_minutes_after_open"]-plan["entry_window_start_minutes_after_open"])
    windows = list(schedules(checks, seconds))
    print("checks",len(checks),checks[-1],"windows",len(windows),"interruptions",
          sum((b-a).total_seconds() >= seconds for a,b in zip(checks,checks[1:])))
    age = plan["max_quote_age_seconds"]
    delay = 5
    total, waits = Counter(), []
    for path in sorted((ROOT/"iex").glob("2026-12-*.json")):
        if not "2026-12-14" <= path.stem <= "2026-12-24":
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
            streams.append(sample(data["quotes"],start,seconds-delay,age-delay,plan["max_spread_bps"]))
        flags = list(combine(*streams,plan["max_mark_skew_seconds"]))
        counts, offsets = replay(flags,windows)
        print(path.stem,flags.count("pass"),counts)
        total.update(counts)
        waits.extend(offsets)
    print(total, "median and maximum wait", (median(waits),max(waits)) if waits else None)


if __name__ == "__main__":
    main()
