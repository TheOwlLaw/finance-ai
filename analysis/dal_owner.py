"""One exploratory major-owner filing comparison. No order functions."""
from decimal import Decimal
from pathlib import Path
import sys
from time import sleep

from finance_ai.afternoon_breadth import load, store
from finance_ai.strategy_experiment import digest
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import evaluate, refresh_registered
from finance_ai.timeutils import utc_now, parse_timestamp

NAME = "dal-owner-20261218"
KEY = "000119312526503585"
DOCUMENT = "10b341da1c3d9d18cb0e20e157b7c3583674479a1370c62ec50e0d3b402333a4"
PIN = "4890ac9568edefdada1434e4f8e54497e7ade38235cf4cab14f26f1dea34a6c6"
FUNDS = ["DAL", "SPY", "JETS"]


def score(days, prices, bps):
    gross = {s: prices[s][days[-1]]["c"] / prices[s][days[0]]["o"] for s in FUNDS}
    net = {s: g * (10000 - bps) / (10000 + bps) - 1 for s, g in gross.items()}
    stress = gross["DAL"] * 9950 / 10050 - 1
    return dict(returns=net, excess={s: net["DAL"] - net[s] for s in FUNDS[1:]},
                stress_excess={s: stress - net[s] for s in FUNDS[1:]})


def register():
    item = load(Path("research_runs/form4-index-review") / (KEY + "-27904.json"))
    result = item["result"]
    if (result["document"] != DOCUMENT or item["key"] != KEY or item["cik"] != 27904
            or result["symbol"] != "DAL" or result["sales"] or not result["purchases"]
            or any(t["direct"] for t in result["purchases"])):
        raise ValueError("Unexpected filing")
    value = sum(Decimal(t["shares"]) * Decimal(t["price"]) for t in result["purchases"])
    plan = dict(first="2026-12-21", last="2026-12-28", sessions=5, feed="sip", orders=False,
                bps=10, accession=KEY, document=DOCUMENT, checked=item["checked"], value=str(value),
                rule="DAL beats both SPY and JETS from first adjusted open to fifth close. "
                     "10 bp per side for each, stress DAL at 50 bp per side.")
    broker, market = clients()
    calendar = broker.calendar(plan["first"], plan["last"])
    clock = parse_timestamp(broker.clock()["timestamp"])
    now = utc_now()
    if abs((clock - now).total_seconds()) > 30 or not parse_timestamp(item["accepted"]) <= parse_timestamp(item["checked"]) <= now:
        raise ValueError("Clock mismatch")
    print(value, evaluate(plan, calendar, Path("research_runs") / NAME, market,
                          max(clock, now), funds=FUNDS, score=score))


def refresh():
    source = load(Path(__file__).with_name("dal_owner_registration.json"))
    if digest(source) != PIN:
        raise ValueError("Registration changed")
    local = Path("research_runs") / NAME / "registration.json"
    if not local.exists():
        local.parent.mkdir(parents=True, exist_ok=True)
        store(local, source)
    if load(local) != source:
        raise ValueError("Local registration mismatch")
    plan = source["plan"]
    broker, market = clients()
    return refresh_registered(Path("."), broker, market, plan, NAME, PIN, funds=FUNDS, score=score)


if __name__ == "__main__":
    if "--register" in sys.argv:
        register()
    else:
        while True:
            try:
                report = refresh()
                print(report, flush=True)
                if report["status"] == "complete":
                    break
            except Exception as exc:
                if "--watch" not in sys.argv:
                    raise
                print(utc_now().isoformat(), type(exc).__name__, flush=True)
            if "--watch" not in sys.argv:
                break
            sleep(900)
