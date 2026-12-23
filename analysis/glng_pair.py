"""Exploratory mixed direct and indirect purchases. No orders."""
from decimal import Decimal
from pathlib import Path
import sys
from time import sleep

from finance_ai.afternoon_breadth import load, store
from finance_ai.strategy_experiment import digest
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import evaluate, refresh_registered
from finance_ai.timeutils import utc_now, parse_timestamp


NAME = "glng-pair-20261223"
PIN = "8450e9888ab09c9d909f782e5fe72b231c68ac040fd2cc1476fc3028244da8e3"
FUNDS = ["GLNG", "SPY", "XLE"]
DOCUMENTS = {
    "000211734226000004": "db784d28815b93fc607c319b34eb4ac2d59621cb0a72f6b52c5086888e295244",
    "000170963026000007": "2e84e27eccb235b8ae663e3336d333e5ec47cecd8507581e3c7a780032c88dd6",
}


def score(days, prices, bps):
    gross = {s: prices[s][days[-1]]["c"] / prices[s][days[0]]["o"] for s in FUNDS}
    net = {s: g * (10000 - bps) / (10000 + bps) - 1 for s, g in gross.items()}
    stress = gross["GLNG"] * 9950 / 10050 - 1
    return dict(returns=net, excess={s: net["GLNG"] - net[s] for s in FUNDS[1:]},
                stress_excess={s: stress - net[s] for s in FUNDS[1:]})


def evidence(now):
    filings = {}
    for key, document in DOCUMENTS.items():
        item = load(Path("research_runs/form4-intake") / (key + ".json"))
        r = item["result"]
        t, = r["purchases"]
        if (r["symbol"] != "GLNG" or r["document"] != document or r["sales"] or r["plan"]
                or t["day"] != "2026-12-22" or not r["insider"]
                or not parse_timestamp(item["published"]) <= parse_timestamp(item["checked"]) <= now):
            raise ValueError("Unexpected filing")
        filings[key] = dict(document=document, checked=item["checked"], owner=r["owner"],
                            direct=t["direct"], value=str(Decimal(t["shares"]) * Decimal(t["price"])))
    if len({f["owner"] for f in filings.values()}) != 2 or {f["direct"] for f in filings.values()} != {True, False}:
        raise ValueError("Expected two owners and both ownership types")
    return filings


def register():
    broker, market = clients()
    calendar = broker.calendar("2026-12-24", "2026-12-31")
    clock = parse_timestamp(broker.clock()["timestamp"])
    now = utc_now()
    if abs((clock - now).total_seconds()) > 30:
        raise ValueError("Clock mismatch")
    plan = dict(first="2026-12-24", last="2026-12-31", sessions=5, feed="sip", orders=False,
                bps=10, filings=evidence(now), quote_screen="failed", funds=FUNDS,
                rule="GLNG must beat SPY and XLE from first adjusted open to fifth close "
                     "at 10 bp per side and again with GLNG charged 50 bp per side.")
    print(evaluate(plan, calendar, Path("research_runs") / NAME, market,
                   max(clock, now), funds=FUNDS, score=score))


def refresh():
    source = load(Path(__file__).with_name("glng_pair_registration.json"))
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
