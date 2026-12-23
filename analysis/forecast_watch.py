"""Save the first verified measurement for each fixed forecast."""
from pathlib import Path
import sys
from time import sleep

from analysis import leader_lag_forward, truce_forecast
from finance_ai.afternoon_breadth import store
from finance_ai.forecast_outcomes import FORECASTS, archive, outcome, validate
from finance_ai.timeutils import parse_timestamp, utc_now


def refresh(root, key, now, check):
    prior = outcome(root, key, now)
    if prior is not None:
        return "scored"
    if now < parse_timestamp(FORECASTS[key][1]):
        return "pending"
    record = dict(key=key, **check())
    validate(key, record, utc_now())
    path = archive(root, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    store(path, record)
    outcome(root, key, utc_now())
    return "scored"


def cycle():
    states = {}
    for key, check in (("fxi", truce_forecast.check), ("lag", leader_lag_forward.check)):
        try:
            states[key] = refresh(Path.cwd(), key, utc_now(), check)
        except Exception as exc:
            states[key] = type(exc).__name__
    print(utc_now().isoformat(), states, flush=True)
    return all(v == "scored" for v in states.values())


if __name__ == "__main__":
    while not cycle() and "--watch" in sys.argv:
        sleep(300)
