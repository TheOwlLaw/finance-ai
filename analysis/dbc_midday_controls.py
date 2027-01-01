"""Within-month DBC opportunity comparison, without changing recorded calls."""
from collections import defaultdict
from statistics import mean
from analysis.dbc_midday_cost import clients, collect, digest, price_window


def controls(calls,market=None):
    months = {d["date"][:7] for d,p,x,y in calls if p=="DBC"}
    for c in calls:
        day,pick,x,_ = c
        if day["date"][:7] in months and pick in ("DBC","Abstain") and x:
            yield price_window(c,market)


def assess(rows):
    groups = defaultdict(list)
    seen = set()
    for r in rows:
        if r["date"] in seen or r["pick"] not in ("DBC","Abstain"):
            raise ValueError("Unexpected comparison")
        seen.add(r["date"])
        if r["status"]=="measured":
            groups[r["date"][:7]].append(r)
    out = []
    for month,block in sorted(groups.items()):
        chosen = [r["dbc_net"] for r in block if r["pick"]=="DBC"]
        others = [r["dbc_net"] for r in block if r["pick"]=="Abstain"]
        if not chosen or not others:
            continue
        baseline = mean(r["dbc_net"] for r in block)
        out.append(dict(month=month,n=len(chosen),others=len(others),pick=mean(chosen),
                        control=mean(others),random=baseline,edge=mean(chosen)-baseline))
    return out


def shuffle(rows,draws=10000):
    from random import Random
    rng = Random(20261229)
    months = assess(rows)
    if not months:
        return None
    pool = {m["month"]:[r["dbc_net"] for r in rows if r["status"]=="measured"
                        and r["date"][:7]==m["month"]] for m in months}
    count = sum(m["n"] for m in months)
    observed = sum(m["pick"]*m["n"] for m in months)/count
    distribution = sorted(sum(sum(rng.sample(pool[m["month"]],m["n"])) for m in months)/count
                          for _ in range(draws))
    return dict(draws=draws,at_least_as_high=sum(x>=observed-1e-12 for x in distribution),
                low=distribution[draws//20],high=distribution[draws*19//20])


if __name__=="__main__":
    import sys
    calls = list(collect())
    if digest(calls)!="f8bc9acdb208fee31ff4abc81fefbacf21aad27efda571de6855fcf1ca22fc17":
        raise ValueError("Changed calls")
    rows = list(controls(calls,clients()[1] if "--capture" in sys.argv else None))
    print(len(rows),[r for r in rows if r["status"]!="measured"])
    months = assess(rows)
    for m in months:
        print(m)
    print({k:mean(r[k] for r in months for _ in range(r["n"])) for k in ("pick","control","random","edge")})
    print(shuffle(rows))
