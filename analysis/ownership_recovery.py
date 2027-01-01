"""Recover delayed observations for fixed studies after a missed local run."""
from datetime import timedelta
from pathlib import Path

from finance_ai.afternoon_breadth import load
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import parse_timestamp


def due(points, now):
    # Give the regular 15-minute poller a full cycle after the data delay.
    eligible = [(when, path) for when, path in points if when + timedelta(minutes=16) <= now]
    if not eligible:
        return False
    when, path = max(eligible)
    return now >= when + timedelta(minutes=32) and not path.exists()


def daily(module, now):
    source = Path(module.__file__).with_name(module.__name__.split(".")[-1]+"_registration.json")
    registration = load(source)
    if digest(registration) != module.PIN or registration["plan"]["orders"] is not False:
        raise ValueError("Unexpected research plan")
    folder = Path("research_runs") / module.NAME
    # Each daily file contains the full series through the latest close.
    points = [(stamp(d, "close"), folder/(d["date"]+".json")) for d in registration["calendar"]]
    if due(points, now):
        return module.refresh()["status"]
    return "no action"


def quotes(module, now):
    # Entry and exit quotes are separate observations.
    for when in (module.ENTRY, module.EXIT):
        if due([(when, module.ROOT/when.strftime("%Y%m%d-%H%M.json"))], now):
            return module.refresh()["status"]
    return "no action"


def recover(now):
    if now >= parse_timestamp("2027-01-13T00:00:00Z"):
        return {}
    from analysis import glng_pair, fairfax, xrn_quotes
    results = {}
    for module, check in ((glng_pair,daily),(fairfax,daily),(xrn_quotes,quotes)):
        try:
            results[module.__name__] = check(module, now)
        except Exception as exc:
            results[module.__name__] = type(exc).__name__
    return results
