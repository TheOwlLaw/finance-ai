"""Score a fixed NVDA downside hypothesis without any order calls."""
import json
from pathlib import Path
import sys
from time import sleep

from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import refresh_registered
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import utc_now

from finance_ai.chip_report import FUNDS, NAME, PIN, score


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
