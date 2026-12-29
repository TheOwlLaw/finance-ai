"""Exploratory spread ranking within eligible political purchase stocks."""
from datetime import timedelta
from statistics import mean, median
from pathlib import Path
from analysis.disclosed_baseline import prior, BASE, stamp, q
from analysis.disclosed_costs import components
from analysis.disclosed_entry import report as opening
from analysis.purchase_quotes import normalize, point_reason


def split(first, entry, names):
    pair = {s: normalize(first.get(s)) for s in [*names, "SPY"]}
    def spread(s):
        a, b = pair[s]["ask"], pair[s]["bid"]
        return (a-b)/(a+b)
    valid = sorted((s for s in names if point_reason(pair, s, entry) == "pass"),
                   key=lambda s: (spread(s), s))
    n = len(valid)//2
    return (valid[:n], valid[len(valid)-n:])


def compare(raw, entry, end, names):
    groups = split(raw["first"], entry, names)
    if not groups[0]:
        return None
    parts = [components(raw, entry, end, names=g) for g in groups]
    if None in parts:
        return None
    tight, wide = parts
    return dict(size=len(groups[0]), tight=sum(tight.values()), wide=sum(wide.values()),
                gross=tight["stocks"]-wide["stocks"], net=sum(tight.values())-sum(wide.values()))


def report(root):
    history = []
    for row in prior(root):
        saved = q.load(root/BASE/(row["date"]+".json"))
        day = saved["day"]
        result = compare(saved["raw"], stamp(day,"open")+timedelta(minutes=7),
                         stamp(day,"close")-timedelta(seconds=5), q.NAMES)
        if result:
            history.append(result)
    if not opening(root):
        raise ValueError("Missing opening record")
    first = q.load(root/q.OUT.with_name("entry-review.json"))["quotes"]
    groups = split(first, q.ENTRY, q.NAMES)
    current = None
    if q.report(root)["status"] == "measured":
        current = compare(dict(first=first, last=q.load(root/q.OUT)["raw"]["last"]),
                          q.ENTRY, q.END, q.NAMES)
    return history, groups, current


if __name__ == "__main__":
    history, groups, current = report(Path.cwd())
    print(groups, current, len(history))
    for k in ("tight","wide","gross","net"):
        v = sorted(r[k] for r in history)
        if len(v)>1:
            print(k, mean(v), median(v), sum(x>0 for x in v), mean(v[:-1]), mean(v[1:]))
