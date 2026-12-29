"""Read only ticker-news poll metadata. Missing logs are unknown coverage."""
from datetime import timedelta
import json

from .timeutils import parse_timestamp


def observations(root):
    for pattern in ("serve-*.log","goal-paper-*.log","worker-*.log"):
        for path in (root/"logs").glob(pattern):
            if path.name.endswith(".err.log"):
                continue
            with path.open("rb") as stream:
                for line in stream:
                    try:
                        news = json.loads(line)["tagged_news"]
                        stamp = parse_timestamp(news["observed"])
                        if stamp:
                            yield stamp, news["status"], news["coverage"]
                    except (KeyError, TypeError, ValueError, AttributeError):
                        continue


def coverage(polls, cutoff):
    # Reports must be created in this UTC day and received more than six hours later.
    start = cutoff - timedelta(hours=18)
    ok, partial = set(), set()
    for stamp, status, reason in polls:
        if start < stamp <= cutoff:
            if status == "ok" and reason in ("overlap", "end"):
                ok.add(stamp)
            else:
                partial.add(stamp)
    times = [start, *sorted(ok), cutoff]
    gaps = [(b-a).total_seconds() for a,b in zip(times,times[1:])]
    return dict(polls=len(ok), limited=len(partial), longest_minutes=round(max(gaps)/60,1),
                continuous=max(gaps)<600 and not partial)


def audit(root, cutoffs):
    polls = list(observations(root))
    return {cutoff:coverage(polls,cutoff) for cutoff in cutoffs}


def study_label(status, item):
    if status == "no_match" and not item["continuous"]:
        return "Coverage incomplete"
    return status.replace("_", " ").capitalize()


def signal_timing(records, polls):
    verified = {t for t, status, reason in polls
                if status == "ok" and reason in ("overlap", "end")}
    rows = []
    for symbol, (_, _, created, received, _) in sorted(records.items()):
        start, end = parse_timestamp(created), parse_timestamp(received)
        if not start or not end or end < start:
            raise ValueError("Invalid news timestamps")
        earlier = sum(start < t < end for t in verified)
        rows.append({"Symbol": symbol, "Delay (min)": round((end-start).total_seconds()/60, 1),
                     "Earlier verified polls": earlier,
                     "First verified poll": ("Unknown" if end not in verified else
                                             "No" if earlier else "Yes")})
    return rows


def registered_timing(root):
    from analysis import late_target_study, late_targets
    from .afternoon_breadth import load
    from .strategy_experiment import digest
    from .timeutils import utc_now

    initial = late_targets.inputs()
    if digest(initial) != late_targets.PIN:
        raise ValueError("Changed initial records")
    polls = list(observations(root))
    groups = [(late_targets.DAY, initial)]
    folder = root/"research_runs/late-targets-v1"
    now = utc_now()
    for day, cutoff in late_target_study.schedule(root):
        status, _ = late_target_study.session(folder, day, cutoff, now)
        if status in ("pending", "due", "scored"):
            records = load(folder/(day["date"]+".call.json"))["records"]
            groups.append((day["date"], records))
    return [{"Session": day, **row} for day, records in groups
            for row in signal_timing(records, polls)]
