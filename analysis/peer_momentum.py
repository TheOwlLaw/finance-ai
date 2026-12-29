"""Compare raw, risk-normalized and peer-adjusted momentum. Research only."""
from pathlib import Path
from statistics import median
import numpy as np

from analysis.leader_lag import early, recent, read, simulate
from finance_ai.afternoon_breadth import load
from finance_ai.strategy_experiment import normalize_bars, choose_target


def scores(prices):
    x = np.asarray(prices, dtype=float)
    if x.ndim != 2 or len(x) != 127 or x.shape[1] < 3 or not np.isfinite(x).all() or (x<=0).any():
        raise ValueError("Need aligned positive closes")
    r = np.diff(np.log(x),axis=0)
    peers = (r.sum(axis=1,keepdims=True)-r)/(r.shape[1]-1)
    centered = peers-peers.mean(axis=0)
    variance = (centered**2).sum(axis=0)
    if (variance<1e-16).any():
        raise ValueError("Constant peer basket")
    beta = (r*centered).sum(axis=0)/variance
    specific = r-beta*peers
    def scaled(values):
        vol = values.std(axis=0)
        if (vol<1e-10).any():
            raise ValueError("Insufficient variation")
        return values.mean(axis=0)/vol
    return scaled(r), scaled(specific)


def choices(days,bars,strategy):
    names = strategy["symbols"]
    x = np.array([[bars[s][d]["c"] for s in names] for d in days])
    for i in range(127,len(days)+1):
        history = x[i-127:i]
        raw = choose_target(dict(zip(names,history.T.tolist())),strategy)
        risk, peer = scores(history)
        def best(v):
            return names[int(v.argmax())] if v.max()>0 else None
        yield days[i-1],(raw,best(risk),best(peer))


def entries(days,bars,strategy):
    for day,(prior,signals) in zip(days[127:],choices(days,bars,strategy)):
        if prior >= day:
            raise ValueError("Signal must precede entry")
        yield day,signals


def disagreements(grid,bars,picks):
    available = 0
    for i,day in enumerate(grid):
        if i < available or i+21>len(grid) or picks[day] != ("DBC","DBC","SPY"):
            continue
        def growth(s):
            return bars[s][grid[i+20]]["c"]/bars[s][day]["o"]
        yield day, round(100*(growth("DBC")-growth("SPY"))*.999/1.001,3)
        available = i+21


def compare(grid,bars,picks,cost):
    runs = []
    for offset in range(21):
        window = grid[offset:offset+21*((len(grid)-offset)//21)]
        if not window:
            raise ValueError("Missing rotations")
        def run(i):
            orders = {d:(picks[d][i],False) for d in window[::21]}
            return simulate(window,bars,orders,cost)
        base = run(0)
        runs.append([base["spy"],base["base"],run(1)["base"],run(2)["base"]])
    for i,label in enumerate(("raw","scaled","peer"),1):
        gaps = [row[i]["net"]-row[0]["net"] for row in runs]
        print(cost,label,"vs SPY pp",round(100*median(gaps),2),"wins",sum(v>0 for v in gaps),
              "drawdown pp",round(100*median(row[i]["drawdown"]-row[0]["drawdown"] for row in runs),2),
              "fills",median(row[i]["trades"] for row in runs))


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    p = load(Path("research_runs/cross-market-shadow-v1/2026-12-28.json"))
    days,bars = normalize_bars(p["bars"],strategy["symbols"],"SPY")
    print(list(choices(days,bars,strategy))[-1],flush=True)
    for days,bars in (early(strategy["symbols"]),recent(strategy)):
        picks = dict(entries(days,bars,strategy))
        grid = [d for d in picks if d>="2007"]
        print(grid[0],grid[-1],list(disagreements(grid,bars,picks)))
        for cost in (10,30):
            compare(grid,bars,picks,cost)
