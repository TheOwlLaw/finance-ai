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
