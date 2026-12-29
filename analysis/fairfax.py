"""One indirect owner event, two share classes. Research only."""
from pathlib import Path
from time import sleep
import sys

from analysis.form4_recover import ARCHIVE, load, store
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import evaluate, refresh_registered
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import utc_now, parse_timestamp

NAME = "fairfax-20261228"
SOURCE = Path(__file__).with_name("fairfax_registration.json")
KEY = "000094787126001134"
FUNDS = ["UAA", "UA", "SPY", "XLY"]
PIN = "bad3e0b4aecb9aa4f44394f96099defee618830fdcd0e4afd1e56496074b823a"


def score(days, prices, bps):
    gross = {s: prices[s][days[-1]]["c"]/prices[s][days[0]]["o"] for s in FUNDS}
    net = {s: g*(10000-bps)/(10000+bps)-1 for s,g in gross.items()}
    basket = (net["UAA"]+net["UA"])/2
    stress = (gross["UAA"]+gross["UA"])/2*9950/10050-1
    return dict(returns=net, basket=basket,
                excess={s:basket-net[s] for s in FUNDS[2:]},
                stress_excess={s:stress-net[s] for s in FUNDS[2:]},
                passed=len(days)==5 and stress>max(net["SPY"],net["XLY"]))


def register():
    item = load(ARCHIVE / f"{KEY}-1336917.json")
    doc = item["result"]["document"]
    if doc != "2f75c2284341f715b8fab2ba07046841920fff80e77829f7356bf426b2015483":
        raise ValueError("Unexpected filing")
    broker, market = clients()
    calendar = broker.calendar("2026-12-29", "2027-01-05")
    clock = parse_timestamp(broker.clock()["timestamp"])
    now = utc_now()
    if abs((clock-now).total_seconds()) > 30 or parse_timestamp(item["checked"]) > now:
        raise ValueError("Observation time mismatch")
    plan = dict(first="2026-12-29", last="2027-01-05", sessions=5, feed="sip",
                orders=False, funds=FUNDS, bps=10, accession=KEY, document=doc,
                checked=item["checked"], accepted=item["accepted"],
                recent_dollars={"UAA":17000000, "UA":6300000},
                rule="Exclude May trades. Equal dollars UAA and UA from first adjusted open "
                     "to fifth close. Must beat SPY and XLY even at 50 bp per side "
                     "on both share classes versus 10 bp on each benchmark.")
    folder = Path("research_runs") / NAME
    print(evaluate(plan, calendar, folder, market, max(now,clock), funds=FUNDS, score=score))


def refresh():
    registration = load(SOURCE)
    if digest(registration) != PIN:
        raise ValueError("Registration changed")
    local = Path("research_runs") / NAME / "registration.json"
    if not local.exists():
        local.parent.mkdir(parents=True, exist_ok=True)
        store(local, registration)
    broker, market = clients()
    return refresh_registered(Path("."), broker, market, registration["plan"], NAME,
                              PIN, funds=FUNDS, score=score)


if __name__ == "__main__":
    if "--register" in sys.argv:
        register()
    else:
        while True:
            try:
                data = refresh()
                print(data, flush=True)
                if data["status"] == "complete":
                    break
            except Exception as exc:
                if "--watch" not in sys.argv:
                    raise
                print(utc_now(), type(exc).__name__, flush=True)
            if "--watch" not in sys.argv:
                break
            sleep(900)
