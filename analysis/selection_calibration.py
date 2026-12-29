"""Walk forward the actual selection threshold with a four-session training lag."""
from collections import Counter
from statistics import fmean, median

from analysis.relative_learning import Learner, early, recent, read, replay, pick

STEP = 21


def predict(models, days, bars, lag=4):
    if lag < 0 or len(models)!=STEP or sorted(set(days)) != days:
        raise ValueError("Invalid history or training lag")
    def trend(i):
        return bars["SPY"][days[i-1]]["c"] > bars["SPY"][days[i-127]]["c"]
    def growth(i):
        return {s:bars[s][days[i+STEP-1]]["c"]/bars[s][days[i]]["o"]
                for s in [*models[0].names,"SPY"]}
    for i in range(127,len(days)-STEP+1):
        prior = i-STEP-lag
        if prior>=127:
            models[(prior-127)%STEP].observe(trend(prior),growth(prior))
        pool = [m.predict(trend(i)) for m in models]
        probs = {s:tuple(fmean(v[s][k] for v in pool) for k in (0,1)) for s in models[0].names}
        picks = [pick(probs,k) for k in (0,1)]
        yield days[i],picks,probs,growth(i)


def summarize(rows,k):
    sample = []
    for _,picks,probs,g in rows:
        s = picks[k]
        if s=="SPY":
            continue
        p = probs[s][k]
        win = g[s]>g["SPY"]
        sample.append((s,p,win,(p-win)**2,100*(g[s]-g["SPY"])*.999/1.001,
                       100*(g[s]-g["QQQ"])*.999/1.001))
    if not sample:
        return None
    return len(sample),dict(Counter(r[0] for r in sample)),[round(fmean(v),5) for v in list(zip(*sample))[1:]]


def study(lag):
    strategy = read("config/paper_trial_v1.json")["strategy"]
    symbols = strategy["symbols"]
    train = early(symbols)
    days,bars = recent(strategy)
    if train[0][-1]>=days[0]:
        raise ValueError("Overlapping panels")
    models = []
    for offset in range(STEP):
        model = Learner(symbols)
        grid = [d for d in train[0][127:] if d>="2007"][offset:]
        list(replay(model,*train,grid[:len(grid)//STEP*STEP],STEP))
        models.append(model)
    prior = fmean(m.predict(False)["QQQ"][1] for m in models)
    rows = list(predict(models,days,bars,lag))
    print(rows[0][0],rows[-1][0],lag,len(rows))
    for k in (0,1):
        print("allocation",Counter(p[k] for _,p,_,_ in rows))
    print("frozen QQQ",prior,fmean((prior-(g["QQQ"]>g["SPY"]))**2 for _,_,_,g in rows))
    for k in (0,1):
        windows = [summarize(rows[o::STEP],k) for o in range(STEP)]
        print(k,summarize(rows,k))
        for col in (2,3,4):
            values = [r[2][col] for r in windows if r]
            print(col,min(values),median(values),max(values))


if __name__ == "__main__":
    for lag in (4,0):
        study(lag)
