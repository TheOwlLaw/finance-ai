"""Expanding ridge forecast for the 21-session QQQ minus SPY return."""
from math import log, tanh
from statistics import median, pstdev, fmean
import numpy as np

from analysis.leader_lag import early, recent, read, simulate

STEP = 21
PAIRS = (("QQQ","SPY"),("TLT","IEF"),("GLD","DBC"),("SPY",None))


def features(days,bars,i):
    if not 64<=i<=len(days):
        raise ValueError("Need 64 prior closes")
    def series(s):
        return [log(bars[s][d]["c"]) if s else 0 for d in days[i-64:i]]
    def strength(a,b):
        ratio = [x-y for x,y in zip(series(a),series(b))]
        vol = pstdev(y-x for x,y in zip(ratio,ratio[1:]))
        return tanh((ratio[-1]-ratio[0])/(max(vol,1e-8)*63**.5))
    return np.array([1.,*(strength(a,b) for a,b in PAIRS)])


class Model:
    def __init__(self):
        self.xx = np.diag([0.]+[12.]*len(PAIRS))
        self.xy = np.zeros(len(PAIRS)+1)

    def observe(self,x,gap):
        self.xx += np.outer(x,x)/STEP
        self.xy += x*gap/STEP

    def forecast(self,x):
        return float(x @ np.linalg.solve(self.xx,self.xy))


def walk(model,days,bars,train=False,*,asset="QQQ"):
    if sorted(set(days))!=days:
        raise ValueError("Out of order")
    xs = {}
    for i in range(64,len(days)+1):
        prior = i-STEP
        if prior in xs:
            def gross(s):
                return bars[s][days[i-1]]["c"]/bars[s][days[prior]]["o"]
            model.observe(xs.pop(prior),gross(asset)-gross("SPY"))
        xs[i] = features(days,bars,i)
        if not train and i<len(days):
            yield days[i],model.forecast(xs[i])


def allocate(predictions,cost,*,asset="QQQ"):
    held = None
    result = {}
    for d,gap in predictions:
        pick = asset if gap>0 else "SPY"
        if held and abs(gap)<=2*cost/10000:
            pick = held
        result[d] = (pick,False)
        held = pick
    return result


def compare(days,bars,signals,cost,buffer=True,*,asset="QQQ"):
    results = []
    for offset in range(STEP):
        start = 64+offset
        grid = days[start:start+STEP*((len(days)-start)//STEP)]
        schedule = allocate([(d,signals[d]) for d in grid[::STEP]],cost if buffer else 0,asset=asset)
        run = simulate(grid,bars,schedule,cost)
        passive = simulate(grid,bars,{grid[0]:(asset,False)},cost)["base"]
        alt = run["base"]
        results.append((100*(alt["net"]-run["spy"]["net"]),100*(alt["net"]-passive["net"]),
                        100*(alt["drawdown"]-passive["drawdown"]),alt["trades"],
                        fmean(v[0]==asset for v in schedule.values())))
    print("switching schedules",sum(r[3]>2 for r in results))
    return [round(median(col),3) for col in zip(*results)], [sum(r[i]>1e-9 for r in results) for i in (0,1)]


def nonoverlapping_windows(days,signals):
    """First nonpositive forecast after each prior 21-session window ends."""
    available = 0
    for i,d in enumerate(days):
        if i>=available and i+STEP<=len(days) and d in signals and signals[d]<=0:
            yield d
            available = i+STEP


if __name__=="__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    train = early(strategy["symbols"])
    days,bars = recent(strategy)
    if train[0][-1]>=days[0]:
        raise ValueError("Overlapping periods")
    model = Model()
    list(walk(model,*train,train=True))
    signals = dict(walk(model,days,bars))
    print(days[64],days[-1],len(signals),min(signals.values()),sum(x<=0 for x in signals.values()))
    print("Nonoverlapping",list(nonoverlapping_windows(days,signals)))
    for low,high in ((-1,0),(0,.002),(.002,.006),(.006,1)):
        values = []
        for i in range(64,len(days)-STEP+1):
            gap = signals[days[i]]
            if low < gap <= high:
                def growth(s):
                    return bars[s][days[i+STEP-1]]["c"]/bars[s][days[i]]["o"]
                values.append((gap,growth("QQQ")-growth("SPY")))
        print(low,high,len(values),[100*fmean(v) for v in zip(*values)])
    for cost in (10,30):
        print(cost,compare(days,bars,signals,cost))
        print("no buffer",cost,compare(days,bars,signals,cost,False))
    from pathlib import Path
    from finance_ai.afternoon_breadth import load
    from finance_ai.strategy_experiment import normalize_bars
    p = load(Path("research_runs/cross-market-shadow-v1/2026-12-28.json"))
    dates,latest = normalize_bars(p["bars"],strategy["symbols"],"SPY")
    print(dates[-1],model.forecast(features(dates,latest,len(dates))))
