"""Record the rolling rule selector separately from the existing QQQ prediction."""
import json
from pathlib import Path
from analysis.rule_selection import BLOCKS, schedules, calls, panel, read, simulate
from analysis.relative_call import registered_call
from finance_ai.strategy_experiment import choose_target, digest
from finance_ai.timeutils import utc_now, parse_timestamp

FILE = Path(__file__).with_suffix(".json")
OPEN = parse_timestamp("2026-12-29T14:30Z")


def build():
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    days,bars = panel(strategy["symbols"])
    step = strategy["rebalance_sessions"]
    window = days[-BLOCKS*step:]
    orders = schedules(window,dict(calls(days,bars,strategy)),step)
    scores = {k:simulate(window,bars,v,plan["cost_bps_each_fill"])["base"]["net"] for k,v in orders.items()}
    choice = max(scores,key=scores.get)
    history = {s:[bars[s][d]["c"] for d in days[-strategy["lookback"]-1:]] for s in strategy["symbols"]}
    momentum = choose_target(history,strategy)
    return dict(days=registered_call()["days"],plan=digest(plan),start=window[0],through=window[-1],
                scores=scores,choice=choice,momentum=momentum,
                target=momentum if choice=="Momentum" else choice,registered=utc_now().isoformat())


if __name__=="__main__":
    data = build()
    if utc_now()>=OPEN:
        raise ValueError("Registration closed")
    with FILE.open("x") as f:
        json.dump(data,f,indent=2)
        f.write("\n")
    print(digest(data),data["scores"],data["target"],data["momentum"],data["registered"])

PIN = "b6895390f18aa316cf9f943f64daaedecc17daffd70405ca63d57140ff4c481e"


def comparison(panel,now):
    data = json.loads(FILE.read_bytes())
    if (digest(data)!=PIN or data["days"]!=registered_call()["days"]
            or not parse_timestamp(data["registered"]) < OPEN or parse_timestamp(data["registered"])>now):
        raise ValueError("Invalid selector record")
    result = dict(data,status=panel["status"])
    if panel["status"]=="scored":
        from analysis.relative_call import due
        if now<due(data["days"][-1]):
            raise ValueError("Premature score")
        gaps = panel["gaps"]
        result["vs_spy"] = gaps[data["target"]]
        result["vs_momentum"] = gaps[data["target"]]-gaps[data["momentum"]]
    return result
