"""Attribution for two long portfolios with identical SPY comparison dates."""
from math import isclose
from analysis.disclosed_costs import components
from analysis.official_sales_prior import BASE, Path, pair, prior, stamp, mean, timedelta


def difference(baskets, raw, entry, end, expected):
    if expected is None:
        return None
    parts = [components(raw,entry,end,names=baskets[key]) for key in ("purchases","sales")]
    if any(p is None for p in parts):
        raise ValueError("Missing paired attribution")
    a,b = parts
    diff = {k:a[k]-b[k] for k in a}
    if not isclose(sum(diff.values()),expected,abs_tol=1e-10):
        raise ValueError("Paired attribution mismatch")
    return diff


def history(root):
    baskets = pair.plan(root)["baskets"]
    parts = []
    for row in prior(root):
        if row["gap"] is None:
            continue
        saved = pair.load(root/BASE/(row["date"]+".json"))
        day = saved["day"]
        parts.append(difference(baskets,saved["raw"],stamp(day,"open")+timedelta(minutes=7),
                                stamp(day,"close")-timedelta(seconds=5),row["gap"]))
    if not parts:
        return None
    return {k:mean(p[k] for p in parts) for k in parts[0]}


def forward(root):
    gap = pair.check(root,write=False).get("purchase_minus_sale_pp")
    if gap is None:
        return None
    saved = pair.load(root/pair.sales.ROOT/"paired-result.json")
    return difference(pair.plan(root)["baskets"],saved["raw"],pair.ENTRY,pair.END,gap)


if __name__=="__main__":
    print(history(Path.cwd()))
    print(forward(Path.cwd()))
