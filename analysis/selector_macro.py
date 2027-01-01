"""Walk-forward QQQ versus SPY research. No order submission."""
from statistics import mean, median
import numpy as np
from analysis.selector_horizon import calls, early, orders, panel, read, simulate, votes

STEP = 21
FIRST = 64 + 36*STEP


def features(days, bars):
    if len(days) != 64 or sorted(set(days)) != days:
        raise ValueError("Need 64 consecutive panel dates in order")
    prices = np.array([[bars[s][d]["c"] for d in days]
                       for s in ("SPY", "QQQ", "EFA", "EEM", "TLT", "IEF")])
    if not np.isfinite(prices).all() or prices.min() <= 0:
        raise ValueError("Invalid closing price")
    monthly = prices[:, -1]/prices[:, -22]-1
    daily = np.diff(np.log(prices[0]))
    return [np.mean(monthly[:4] > 0), daily[-21:].std()-daily.std(),
            monthly[4]-monthly[5], monthly[1]-monthly[0]]


def estimates(history, bars):
    if len(history) < FIRST:
        raise ValueError("Need 36 matured training periods")
    sample = history[-FIRST:]
    if sorted(set(sample)) != sample:
        raise ValueError("Invalid history")
    x = np.array([features(sample[i:i+64],bars) for i in range(0,37*STEP,STEP)])
    def returns(s):
        return np.array([bars[s][sample[i+STEP-1]]["c"]/bars[s][sample[i]]["o"]-1
                         for i in range(64,FIRST,STEP)])
    y = returns("QQQ")-returns("SPY")
    scale = x[:-1].std(axis=0)
    z = (x-x[:-1].mean(axis=0))/np.where(scale<1e-10,1,scale)
    train = z[:-1]
    weights = np.linalg.solve(train.T@train + len(y)*np.eye(4), train.T@(y-y.mean()))
    return float(y.mean()+z[-1]@weights), float(y.mean())


def forecast(history, bars):
    return estimates(history, bars)[0]


def evaluate(grid, bars):
    predictions = {}
    errors = []
    for i in range(FIRST, len(grid)-STEP+1):
        model, baseline = estimates(grid[i-FIRST:i], bars)
        predictions[grid[i]] = model
        def gross(symbol):
            return bars[symbol][grid[i+STEP-1]]["c"]/bars[symbol][grid[i]]["o"]
        actual = gross("QQQ") - gross("SPY")
        errors.append(((actual-model)**2, (actual-baseline)**2))
    return predictions, tuple(100*mean(e)**0.5 for e in zip(*errors))


def guard(schedule, predictions, fee):
    return {d:("SPY",flag) if s=="QQQ" and predictions[d] < -2*fee/10000 else (s,flag)
            for d,(s,flag) in schedule.items()}


def replay(grid, bars, picks, predictions, fee):
    daily = dict(votes(grid,bars,picks,STEP,fee))
    for i in range(FIRST,len(grid)-62):
        window = grid[i:i+63]
        original = orders(grid,picks,daily,i,63,STEP)
        new = guard(original,predictions,fee)
        base = simulate(window,bars,original,fee)
        revised = simulate(window,bars,new,fee)["base"]["net"]
        before = base["base"]["net"]
        spy = base["spy"]["net"]
        yield original!=new,100*(revised-before),before>spy+1e-11,revised>spy+1e-11


if __name__=="__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for source in (early,panel):
        days,bars = source(strategy["symbols"])
        picks = dict(calls(days,bars,strategy))
        grid = [d for d in picks if d>="2007"]
        predictions, rmse = evaluate(grid,bars)
        print("Model and trailing mean RMSE (pp)",rmse)
        print(grid[FIRST],grid[-1],forecast(grid,bars),features(grid[-64:],bars))
        for fee in (10,30):
            rows = list(replay(grid,bars,picks,predictions,fee))
            changed = [r[1] for r in rows if r[0]]
            offsets = [mean(r[1] for r in rows[i::63]) for i in range(63)]
            print(fee,len(rows),len(changed),mean(changed),sum(x>1e-9 for x in offsets),
                  median(offsets),mean(r[2] for r in rows),mean(r[3] for r in rows))
