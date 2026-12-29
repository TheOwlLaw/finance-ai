"""Register one pre-open forecast. Reuse the three-fund study's price archive."""
from pathlib import Path
from statistics import mean
import json

from analysis.relative_learning import Learner, early, recent, replay, pick, read
from analysis.trio_forward import registration, validate, due, normalize_bars, TRIO
from finance_ai.afternoon_breadth import load
from finance_ai.timeutils import utc_now, parse_timestamp
from finance_ai.strategy_experiment import digest

FILE = Path(__file__).with_name("relative_call.json")


def predict():
    symbols = read("config/paper_trial_v1.json")["strategy"]["symbols"]
    panels = early(symbols), recent(read("config/paper_trial_v1.json")["strategy"])
    panel = load(Path("research_runs/cross-market-shadow-v1/2026-12-28.json"))
    dates, data = normalize_bars(panel["bars"], symbols, "SPY")
    if dates[-1] != "2026-12-28" or panels[-1][0][-1] > dates[-1]:
        raise ValueError("Unexpected input date")
    trend = data["SPY"][dates[-1]]["c"] > data["SPY"][dates[-127]]["c"]
    forecasts = []
    for offset in range(21):
        model = Learner(symbols)
        for days, bars in panels:
            grid = [d for d in days[127:] if d >= "2007"][offset:]
            list(replay(model,days,bars,grid[:len(grid)//21*21],21))
        forecasts.append(model.predict(trend))
    probs = {s:[mean(f[s][i] for f in forecasts) for i in (0,1)] for s in model.names}
    return dict(registered=utc_now().isoformat(), days=registration()["calendar"][1:22],
                training_end=panels[-1][0][-1], trend=trend, probabilities=probs,
                conditional=pick(probs,0), pooled=pick(probs,1))


if __name__ == "__main__":
    call = predict()
    if not utc_now() < parse_timestamp("2026-12-29T14:30Z"):
        raise ValueError("Registration closed")
    with FILE.open("x") as f:
        json.dump(call,f,indent=2)
        f.write("\n")
    print(call,digest(call))

PIN = "aec6244622fe341149c06a527abcf941921dae5fc99d76de445af16376f8391d"


def registered_call():
    call = json.loads(FILE.read_bytes())
    plan = registration()
    days = call["days"]
    if (digest(call) != PIN or days != plan["calendar"][1:22] or
            not parse_timestamp(call["registered"]) < parse_timestamp("2026-12-29T14:30Z")):
        raise ValueError("Changed forecast")
    return call


def snapshot(root, now):
    call = registered_call()
    plan = registration()
    days = call["days"]
    result = dict(status="pending", probabilities=call["probabilities"]["QQQ"])
    if now < due(days[-1]):
        return result
    result["status"] = "awaiting prices"
    for day in plan["calendar"][21:]:
        path = root/"research_runs/trio-forward"/(day+".json")
        if not path.exists():
            continue
        record = load(path)
        validate(record, plan, now, day)
        _, bars = normalize_bars(record["raw"], TRIO, "SPY")
        def gross(symbol):
            return bars[symbol][days[-1]]["c"]/bars[symbol][days[0]]["o"]
        gap = 100*(gross("QQQ")-gross("SPY"))*9990/10010
        result.update(status="scored", gap=gap, losses=[(p-(gap>0))**2 for p in result["probabilities"]])
        break
    return result


def panel_snapshot(root, now):
    """Score all fixed forecasts as one cross-section, without selecting winners."""
    from statistics import mean
    call = registered_call()
    probs, days = call["probabilities"], call["days"]
    result = dict(status="pending", forecasts=probs)
    if now < due(days[-1]):
        return result
    result["status"] = "awaiting prices"
    for day in registration()["calendar"][21:]:
        if due(day) > now:
            break
        path = root/"research_runs/cross-market-shadow-v1"/(day+".json")
        if not path.exists():
            continue
        data = load(path)
        observed = parse_timestamp(data["observed"])
        if observed < due(day):
            continue
        if (data["plan"]["id"] != "cross-market-shadow-v1" or data["result"]["day"] != day
                or not due(days[-1]) <= observed <= now or observed >= parse_timestamp(data["next_open"])):
            raise ValueError("Invalid price snapshot")
        dates, bars = normalize_bars(data["bars"], ["SPY", *probs], "SPY")
        if dates != data["days"] or dates[-1] != day or [d for d in dates if days[0]<=d<=days[-1]] != days:
            raise ValueError("Incomplete evaluation calendar")
        def growth(s):
            return bars[s][days[-1]]["c"]/bars[s][days[0]]["o"]
        gaps = {s:100*(growth(s)-growth("SPY"))*9990/10010 for s in probs}
        losses = [mean((p[k]-(gaps[s]>0))**2 for s,p in probs.items()) for k in (0,1)]
        result.update(status="scored", gaps=gaps, losses=losses, source_day=day)
        break
    return result
