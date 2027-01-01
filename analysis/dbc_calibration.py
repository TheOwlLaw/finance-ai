"""Does the DBC ridge adjustment improve forecasts when it is large?"""
from statistics import mean, median
from analysis.dbc_ridge import Baseline, Model, STEP, early, features, panel, read, walk


def samples():
    names = read("config/paper_trial_v1.json")["strategy"]["symbols"]
    train = early(names)
    days, bars = panel(names)
    if train[0][-1] >= days[0]:
        raise ValueError("Overlapping panels")
    estimates = []
    for model in (Model(), Baseline()):
        list(walk(model, *train, train=True, asset="DBC"))
        values = dict(walk(model, days, bars, asset="DBC"))
        estimates.append(values)
        print(type(model).__name__, "next gap pp", 100*model.forecast(features(days,bars,len(days))))
    for i in range(64, len(days)-STEP+1):
        def growth(asset):
            return bars[asset][days[i+STEP-1]]["c"]/bars[asset][days[i]]["o"]
        ridge, base = (100*v[days[i]] for v in estimates)
        yield days[i], ridge-base, 100*(growth("DBC")-growth("SPY"))-base


def score(rows):
    # Positive loss gain means the adjustment reduced squared prediction error.
    return (len(rows), mean(abs(x) for _,x,y in rows),
            mean(y if x>0 else -y for _,x,y in rows),
            mean(y*y-(y-x)**2 for _,x,y in rows))


if __name__ == "__main__":
    data = list(samples())
    print("entry dates", data[0][0], data[-1][0])
    for start, stop in (("2017","2027"),("2017","2022"),("2022","2027")):
        for lo, hi in ((0,.25),(.25,.5),(.5,float("inf"))):
            groups = [[r for r in data[k::STEP] if start<=r[0]<stop and lo<=abs(r[1])<hi]
                      for k in range(STEP)]
            scores = [score(g) for g in groups if g]
            print(start,stop,lo,hi,"median n, adjustment, aligned outcome, loss gain",
                  [round(median(v),3) for v in zip(*scores)],
                  "improved",sum(s[-1]>0 for s in scores),"of",len(scores))
    for start in ("2017","2022"):
        groups = [[r for r in data[k::STEP] if r[0]>=start and -.25<r[1]<0]
                  for k in range(STEP)]
        scores = [score(g) for g in groups if g]
        print(start,"small negative", [round(median(v),3) for v in zip(*scores)],
              "improved",sum(s[-1]>0 for s in scores),"of",len(scores))
