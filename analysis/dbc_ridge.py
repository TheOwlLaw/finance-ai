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


def disagreements(days,bars,signals,plain):
    """Compare one fully invested hold per forecast, with equal entry and exit fees."""
    for i in range(64,len(days)-STEP+1):
        start,end = days[i],days[i+STEP-1]
        model_dbc = signals[start]>0
        if model_dbc == (plain[start]>0):
            continue
        def wealth(s):
            return bars[s][end]["c"]/bars[s][start]["o"]*.999/1.001
        gap = 100*(wealth("DBC")-wealth("SPY"))
        yield dict(entry=start,end=end,model_dbc=model_dbc,advantage=gap if model_dbc else -gap)


def diagnose(rows):
    from analysis.dbc_start_bounds import bounds
    selected = []
    for row in rows:
        if not selected or selected[-1]["end"]<row["entry"]:
            selected.append(row)
    return dict(days=len(rows),dbc=sum(r["model_dbc"] for r in rows),
                earliest=bounds(selected,lambda r:r["advantage"]),
                sensitivity=bounds(rows,lambda r:r["advantage"]))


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
    print("baseline pp",100*baseline.forecast(features(days,bars,len(days))))
    rows = list(disagreements(days,bars,signals,plain))
    print("disagreement",diagnose(rows))
    print("DBC calls",diagnose([r for r in rows if r["model_dbc"]]))
    print("SPY calls",diagnose([r for r in rows if not r["model_dbc"]]))
    from analysis.leader_lag import calls
    leaders = dict(calls(days,bars,read("config/paper_trial_v1.json")["strategy"]))
    momentum = {d:float(d in leaders and leaders[d][0]=="DBC") for d in signals}
    overrides = [r for r in disagreements(days,bars,signals,momentum)
                 if not r["model_dbc"] and plain[r["entry"]]<=0]
    print("SPY vs momentum DBC",diagnose(overrides))
    print("ridge",accuracy(days,bars,signals))
    print("average",accuracy(days,bars,plain))
    for cost in (10,30):
        print(cost,compare(days,bars,signals,cost,asset="DBC"))
