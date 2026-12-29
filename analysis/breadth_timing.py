"""Compare breadth timing to all independent circular offsets within three blocks."""
from itertools import product
from statistics import mean
from math import prod,isclose
from analysis.afternoon_hold import historical, replay
from analysis.breadth_earlier import earlier


def rotations(block,bps):
    if not block or not 0<=bps<10000:
        raise ValueError("Bad window")
    picks = [r["target"] for r in block]
    def growth(r,s):
        return r["exit"][s]["bid"]/r["entry"][s]["ask"]*(10000-bps)/(10000+bps)
    return [prod(growth(r,picks[(i+k)%len(block)]) for i,r in enumerate(block))
            for k in range(len(block))]


def study(rows,bps=10):
    if len(rows)!=63 or any(r["status"]!="measured" for r in rows):
        raise ValueError("Need 63 complete sessions")
    results = {r["policy"]:r["return_pct"] for r in replay(rows,bps)}
    groups = [rotations(rows[i:i+21],bps) for i in range(0,63,21)]
    values = [100*(prod(v)-1) for v in product(*groups)]
    if not isclose(values[0],results["Daily"],abs_tol=1e-9):
        raise ValueError("Inconsistent actual return")
    def daily(s):
        return 100*(prod(r["exit"][s]["bid"]/r["entry"][s]["ask"]*(10000-bps)/(10000+bps)
                         for r in rows)-1)
    return dict(start=rows[0]["day"],end=rows[-1]["day"],fee=bps,
                active=values[0],daily_spy=daily("SPY"),daily_rsp=daily("RSP"),daily_qqq=daily("QQQ"),
                hold_spy=results["SPY"],timing=values[0]-mean(values),total=len(values),
                matched=sum(v>=values[0]-1e-10 for v in values),
                blocks=[100*(g[0]-mean(g)) for g in groups])


if __name__=="__main__":
    for rows in (historical(),list(earlier())):
        for fee in (0,10):
            print(study(rows,fee))
