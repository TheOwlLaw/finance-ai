"""Score a fixed NVDA downside hypothesis without any order calls."""
import json
from pathlib import Path
import sys
from time import sleep

from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import refresh_registered
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import utc_now

PIN = "ccf419d125ec5a222f40011dfc6aa925783f9bec7a22934db18bccf5e010da31"
NAME = "chip-policy-forward-v1"
FUNDS = ("NVDA", "SOXX", "SPY")


def score(days, prices, bps):
    net = {s: prices[s][days[-1]]["c"] / prices[s][days[0]]["o"]
           * (10000-bps)/(10000+bps) - 1 for s in FUNDS}
    excess = {s: net["NVDA"] - net[s] for s in FUNDS[1:]}
    return dict(returns=net, excess=excess,
                trails_both=all(x < 0 for x in excess.values()) if len(days) == 5 else None)


def refresh():
    source = json.loads(Path(__file__).with_name("chip_forward_registration.json").read_bytes())
    if digest(source["payload"]) != PIN or source["sha"] != PIN:
        raise ValueError("Unexpected registration")
    local = Path("research_runs") / NAME / "registration.json"
    if not local.exists():
        local.parent.mkdir(parents=True, exist_ok=True)
        with local.open("x") as stream:
            json.dump(source, stream)
    broker, market = clients()
    return refresh_registered(Path("."), broker, market, source["payload"]["plan"],
                              NAME, PIN, funds=FUNDS, score=score)


if __name__ == "__main__":
    while True:
        try:
            result = refresh()
            print(result, flush=True)
            if result["status"] == "complete":
                break
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now().isoformat(), type(exc).__name__, flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(900)
