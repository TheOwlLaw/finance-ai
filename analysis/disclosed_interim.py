"""Fixed December 29 interim disclosure replay. No trial orders or closing scores."""
from math import isclose
from analysis.disclosed_sectors import peers, q, point_reason, normalize
from analysis.disclosed_entry import report as review
from analysis.disclosed_costs import components, paired_costs

FILE = q.OUT.with_name("interim-1700.json")
PIN = "8e0ebd44857b433ddc03e4ba6470d599fe217c88e521f8e81cfe1d3fdf8a6028"
END = q.parse_timestamp("2026-12-29T17:00Z")


def breakdown(raw,picks):
    names = list(picks)
    result = q.replay(names,q.ENTRY,END,raw)
    parts = components(raw,q.ENTRY,END,names=names)
    if parts is None:
        raise ValueError("Incomplete prices")
    def growth(s):
        mids = []
        for key,t in (("first",q.ENTRY),("last",END)):
            pair = {a:normalize(raw[key].get(a)) for a in (s,"SPY")}
            if point_reason(pair,s,t)!="pass":
                raise ValueError("Invalid reference quote")
            mids.append((pair[s]["ask"]+pair[s]["bid"])/2)
        return mids[1]/mids[0]
    spy = growth("SPY")
    rows = []
    for s,peer in picks.items():
        active = s not in result["rejected"]
        ref = growth(peer or "SPY") if active else 1.
        traded = raw["last"][s]["bp"]/raw["first"][s]["ap"]*.999/1.001 if active else 1.
        rows.append({"Ticker":s,"Reference":(peer or "SPY") if active else "Cash",
                     "Contribution vs SPY (pp)":100*(traded-spy)/len(names),
                     "Contribution vs reference (pp)":100*(traded-ref)/len(names)})
    if not isclose(sum(r["Contribution vs SPY (pp)"] for r in rows),result["gap_pp"],abs_tol=1e-9):
        raise ValueError("Contributions disagree")
    return dict(parts=parts,rows=rows,**paired_costs(parts,raw))


def report(root):
    if not review(root):
        raise ValueError("Missing opening prices")
    saved = q.load(root/FILE)
    if q.digest(saved)!=PIN or not END<q.parse_timestamp(saved["checked"])<=q.utc_now():
        raise ValueError("Changed interim data")
    first = q.load(root/q.OUT.with_name("entry-review.json"))["quotes"]
    if first["SPY"]!=saved["first"]["SPY"]:
        raise ValueError("Benchmark mismatch")
    return breakdown(dict(first={**saved["first"],**first},last=saved["last"]),peers(root))
