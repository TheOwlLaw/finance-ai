"""Explain relative returns while preserving original quote eligibility and weights."""
from datetime import timedelta
from math import isclose
from pathlib import Path
from statistics import mean
from analysis.disclosed_baseline import BASE, prior, q, stamp


def components(raw,entry,end,*,names=None):
    names = q.NAMES if names is None else names
    if not names or len(set(names))!=len(names) or 'SPY' in names:
        raise ValueError('Expected distinct non-benchmark stocks')
    result = q.replay(names,entry,end,raw)
    if result["gap_pp"] is None or not result["entered"]:
        return None
    first,last = raw["first"],raw["last"]
    def mid(row):
        return (row["ap"]+row["bp"])/2
    def growth(s):
        return mid(last[s])/mid(first[s])
    spy = growth("SPY")
    active = [s for s in names if s not in result["rejected"]]
    scale = 100/len(names)
    cash = scale*len(result["rejected"])*(1-spy)
    gross = sum(growth(s) for s in active)
    crossed = sum(last[s]["bp"]/first[s]["ap"] for s in active)
    parts = dict(stocks=scale*(gross-len(active)*spy),cash=cash,
                 spread=scale*(crossed-gross),fees=scale*crossed*(.999/1.001-1))
    if not isclose(sum(parts.values()),result["gap_pp"],abs_tol=1e-10):
        raise ValueError("Attribution mismatch")
    return parts


def paired_costs(parts,raw):
    """Also compare with a same-day SPY purchase and sale, at identical fees."""
    first,last = (raw[k]["SPY"] for k in ("first","last"))
    mid = (last["ap"]+last["bp"])/(first["ap"]+first["bp"])
    traded = last["bp"]/first["ap"]*.999/1.001
    drag = -parts["spread"]-parts["fees"]
    gross = parts["stocks"]+parts["cash"]
    return dict(gross=gross,drag=drag,original=gross-drag,
                matched=gross-drag+100*(mid-traded))


def history(root,*,paired=False):
    parts = []
    for row in prior(root):
        saved = q.load(root/BASE/(row["date"]+".json"))
        day = saved["day"]
        part = components(saved["raw"],stamp(day,"open")+timedelta(minutes=7),
                          stamp(day,"close")-timedelta(seconds=5))
        if part is None or not isclose(sum(part.values()),row["gap"],abs_tol=1e-10):
            raise ValueError("Changed session score")
        parts.append(paired_costs(part,saved['raw']) if paired else part)
    if paired:
        return parts
    return {k:mean(r[k] for r in parts) for k in parts[0]}


def forward(root,*,paired=False):
    row = q.report(root)
    if row["status"]!="measured":
        return None
    parts = components(q.load(root/q.OUT)["raw"],q.ENTRY,q.END)
    if not parts or not isclose(sum(parts.values()),row["gap_pp"],abs_tol=1e-10):
        raise ValueError("Forward score mismatch")
    return paired_costs(parts,q.load(root/q.OUT)["raw"]) if paired else parts


if __name__=="__main__":
    print(history(Path.cwd()))
    print(forward(Path.cwd()))
