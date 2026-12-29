"""Transfer the existing four-feature QQQ model to DBC without refitting hyperparameters."""
from pathlib import Path
from statistics import mean
from analysis.relative_ridge import STEP
from analysis.relative_ridge import Model, walk, compare, early, features, read
from finance_ai.form4_forward import clients
from finance_ai.afternoon_breadth import load,store
from finance_ai.strategy_experiment import normalize_bars

CACHE = Path("research_runs/dbc-ridge-dec28.json")


def panel(names):
    if not CACHE.exists():
        broker,market = clients()
        if market.feed!="sip":
            raise ValueError("Unexpected feed")
        dates = [r["date"] for r in broker.calendar("2017-01-03","2026-12-28")]
        raw = market.daily_bars_batch(names,dates[0],dates[-1]+"T23:59:59Z")
        store(CACHE,dict(dates=dates,raw=raw))
    saved = load(CACHE)
    days,bars = normalize_bars(saved["raw"],names,"SPY")
    if days!=saved["dates"] or days[-1]!="2026-12-28" or any(sorted(bars[s])!=days for s in names):
        raise ValueError("Incomplete history")
    return days,bars


class Baseline(Model):
    def forecast(self,x):
        return float(self.xy[0]/self.xx[0,0])


def accuracy(days,bars,signals):
    errors = []
    for i in range(64,len(days)-STEP+1):
        def growth(s):
            return bars[s][days[i+STEP-1]]["c"]/bars[s][days[i]]["o"]
        actual = growth("DBC")-growth("SPY")
        estimate = signals[days[i]]
        errors.append((100*(estimate-actual),estimate*actual>0))
    return dict(count=len(errors),rmse=mean(e*e for e,_ in errors)**.5,
                correct=mean(hit for _,hit in errors))


if __name__=="__main__":
    names = read("config/paper_trial_v1.json")["strategy"]["symbols"]
    train = early(names)
    days,bars = panel(names)
    if train[0][-1]>=days[0]:
        raise ValueError("Overlapping dates")
    model = Model()
    list(walk(model,*train,train=True,asset="DBC"))
    signals = dict(walk(model,days,bars,asset="DBC"))
    print(days[64],days[-1],"forecast pp",100*model.forecast(features(days,bars,len(days))))
    baseline = Baseline()
    list(walk(baseline,*train,train=True,asset="DBC"))
    plain = dict(walk(baseline,days,bars,asset="DBC"))
    print("ridge",accuracy(days,bars,signals))
    print("average",accuracy(days,bars,plain))
    for cost in (10,30):
        print(cost,compare(days,bars,signals,cost,asset="DBC"))
