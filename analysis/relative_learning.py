"""Walk-forward probability of exceeding SPY over the next 21 sessions."""
from collections import Counter
from pathlib import Path
from statistics import mean, median

from analysis.leader_lag import early, recent, calls, read
from analysis.volatility_sizing import simulate
from finance_ai.afternoon_breadth import load
from finance_ai.strategy_experiment import normalize_bars


class Learner:
    def __init__(self, symbols):
        self.names = [s for s in symbols if s != "SPY"]
        self.wins, self.count = Counter(), Counter()

    def predict(self, trend):
        result = {}
        for s in self.names:
            pooled = (6+self.wins[s])/(12+self.count[s])
            key = (s, trend)
            result[s] = ((12*pooled+self.wins[key])/(12+self.count[key]), pooled)
        return result

    def observe(self, trend, growth):
        for s in self.names:
            for key in (s, (s, trend)):
                self.count[key] += 1
                self.wins[key] += growth[s] > growth["SPY"]


def pick(probs, index):
    best = max(probs, key=lambda s: probs[s][index])
    return best if probs[best][index] > .55 else "SPY"


def replay(model, days, bars, window, step):
    indices = {d:i for i,d in enumerate(days)}
    if len(window)%step:
        raise ValueError("Incomplete block")
    for j in range(0,len(window),step):
        day = window[j]
        i = indices[day]
        if i < 127 or days[i:i+step] != window[j:j+step]:
            raise ValueError("Incomplete history or nonconsecutive block")
        trend = bars["SPY"][days[i-1]]["c"] > bars["SPY"][days[i-127]]["c"]
        probs = model.predict(trend)
        picks = tuple(pick(probs,k) for k in (0,1))
        end = window[j+step-1]
        growth = {s:bars[s][end]["c"]/bars[s][day]["o"] for s in [*model.names,"SPY"]}
        losses = tuple(mean((p[k]-(growth[s]>growth["SPY"]))**2 for s,p in probs.items())
                       for k in (0,1))
        model.observe(trend, growth)
        yield day, picks, losses


def main():
    strategy = read("config/paper_trial_v1.json")["strategy"]
    symbols, step = strategy["symbols"], strategy["rebalance_sessions"]
    train, test = early(symbols), recent(strategy)
    if train[0][-1] >= test[0][0]:
        raise ValueError("Overlapping panels")
    days, bars = test
    base = dict(calls(days,bars,strategy))
    latest = load(Path("research_runs/cross-market-shadow-v1/2026-12-24.json"))
    dates, data = normalize_bars(latest["bars"],symbols,"SPY")
    trend = data["SPY"][dates[-1]]["c"] > data["SPY"][dates[-127]]["c"]
    results = {10:[],30:[]}
    scores, decisions = [], Counter()
    holdings = [Counter(),Counter()]
    for offset in range(step):
        model = Learner(symbols)
        def blocks(grid):
            return grid[offset:offset+step*((len(grid)-offset)//step)]
        list(replay(model,*train,blocks([d for d in train[0][127:] if d >= "2007"]),step))
        window = blocks(list(base))
        rows = list(replay(model,days,bars,window,step))
        for _,picks,_ in rows:
            for k,s in enumerate(picks):
                holdings[k][s] += 1
        decisions[pick(model.predict(trend),0)] += 1
        scores.append([mean(loss[k] for _,_,loss in rows) for k in (0,1)])
        schedules = [{d:(p[k],1.) for d,p,_ in rows} for k in (0,1)]
        schedules.append({d:(base[d][0],float(bool(base[d][0]))) for d,_,_ in rows})
        schedules.extend([{window[0]:(s,1.)} for s in ("SPY","QQQ")])
        for fee in results:
            results[fee].append([simulate(window,bars,s,fee) for s in schedules])
    print(holdings)
    print(dates[-1], decisions, "Brier", *map(median,zip(*scores)),sum(a<b for a,b in scores))
    for fee, runs in results.items():
        for i,label in enumerate(("trend","pooled","momentum","SPY","QQQ")):
            print(fee,label, [round(100*median(r[i][j] for r in runs),2) for j in (0,1)],
                  "trend wins",sum(r[0][0]>r[i][0]+1e-10 for r in runs))


if __name__ == "__main__":
    main()
