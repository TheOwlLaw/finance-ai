"""Sensitivity of quoted selector gaps to exceptional trials and consecutive years."""
import json
from math import isfinite
from pathlib import Path
from statistics import mean

from analysis.selector_quote_results import replay
from finance_ai.strategy_experiment import digest


def sensitivity(rows, symbol):
    if len(rows) <= 4 or any(r["start"] >= r["end"] or not isfinite(r[symbol]) for r in rows):
        raise ValueError("Need at least five complete trials")
    if any(a["end"] >= b["start"] for a,b in zip(rows,rows[1:])):
        raise ValueError("Overlapping or unordered trials")
    gaps = [r[symbol] for r in rows]
    result = {"mean":round(mean(gaps),4)}
    for n in (1,4):
        starts = range(len(rows)-n+1)
        def total(i):
            return sum(gaps[i:i+n])
        for label,choose in (("best",max),("worst",min)):
            i = choose(starts,key=total)
            result[label+str(n)] = dict(start=rows[i]["start"],end=rows[i+n-1]["end"],
                remaining=round(mean(gaps[:i]+gaps[i+n:]),4))
    return result


if __name__ == "__main__":
    plan,count,rows,_,_ = replay()
    if count != len(rows):
        raise ValueError("Incomplete quote history")
    stats = {s:sensitivity(rows,s) for s in ("SPY","QQQ")}
    data = dict(plan=digest(plan),stats=stats,rows=[dict(start=r["start"],end=r["end"],
                SPY=round(r["SPY"],5),QQQ=round(r["QQQ"],5)) for r in rows])
    Path("analysis/selector_sensitivity.json").write_text(json.dumps(data,indent=2)+"\n")
    print(digest(data),stats)
