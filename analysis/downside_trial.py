"""Track the fixed December forecast without placing orders."""
import json
from pathlib import Path
import sys
from time import sleep

from finance_ai.downside_report import FUNDS, NAME, PIN, SOURCE, score
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import refresh_registered
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import utc_now


def run(root=Path(".")):
    folder = root/"research_runs"/NAME
    source = json.loads((root/SOURCE).read_bytes())
    if digest(source["payload"]) != PIN or source["sha"] != PIN:
        raise ValueError("Invalid forecast")
    plan = source["payload"]["plan"]
    if digest(json.loads((folder/"history.json").read_bytes())) != plan["history"]:
        raise ValueError("History changed")
    broker, market = clients()
    report = refresh_registered(root, broker, market, plan, NAME, PIN, funds=FUNDS, score=score)
    if report is None:
        raise ValueError("Missing local registration")
    return report


if __name__ == "__main__":
    while True:
        try:
            result = run()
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
