"""Walk forward the averaged QQQ probabilities from the December 29 call."""
from statistics import mean, median
from analysis.relative_learning import Learner, early, recent, read, replay

STEP = 21


def forecasts(models, days, bars, symbol='QQQ'):
    if len(models) != STEP or sorted(set(days)) != days:
        raise ValueError("Expected one model per offset and ordered dates")
    def trend(i):
        return bars["SPY"][days[i-1]]["c"] > bars["SPY"][days[i-127]]["c"]
    def growth(i):
        return {s:bars[s][days[i+STEP-1]]["c"]/bars[s][days[i]]["o"] for s in (symbol,"SPY")}
    for i in range(127,len(days)-STEP+1):
        prior = i-STEP
        if prior >= 127:
            models[(prior-127)%STEP].observe(trend(prior), growth(prior))
        values = [m.predict(trend(i))[symbol] for m in models]
        probabilities = tuple(map(mean,zip(*values)))
        realized = growth(i)
        yield probabilities, realized[symbol] > realized["SPY"]


def initialize(symbol="QQQ", panels=None):
    strategy = read("config/paper_trial_v1.json")["strategy"]
    train, test = panels or (early(strategy["symbols"]), recent(strategy))
    if train[0][-1] >= test[0][0]:
        raise ValueError("Overlapping panels")
    models = []
    for offset in range(STEP):
        model = Learner([symbol,"SPY"])
        grid = [d for d in train[0][127:] if d >= "2007"][offset:]
        list(replay(model,*train,grid[:len(grid)//STEP*STEP],STEP))
        models.append(model)
    return models, train, test


def main():
    models, _, test = initialize()
    baseline = mean(m.predict(False)["QQQ"][1] for m in models)
    rows = list(forecasts(models,*test))
    print("Entry range",test[0][127],test[0][-STEP],"fixed prior",baseline)
    for k in (0,1):
        results = []
        for offset in range(STEP):
            sample = rows[offset::STEP]
            band = [(p[k],y) for p,y in sample if .55 <= p[k] < .60]
            if not band:
                raise ValueError("Empty calibration band")
            results.append((len(band),mean(p for p,y in band),mean(y for p,y in band),
                            mean((p[k]-y)**2 for p,y in sample),
                            mean((baseline-y)**2 for p,y in sample)))
        print(("trend","pooled")[k], "count, predicted, actual, loss, fixed loss")
        for col in zip(*results):
            print(*(round(v,5) for v in (min(col),median(col),max(col))))
        print("lower loss",sum(r[-2]<r[-1] for r in results))


if __name__ == "__main__":
    main()
