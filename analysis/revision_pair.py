"""Prospective earnings revision comparison using public filings and prices only."""
from decimal import Decimal
from pathlib import Path
import re
import sys
from time import sleep

from analysis.wgo_revision import archive, changes, KEYS
from finance_ai.afternoon_breadth import load, store
from finance_ai.strategy_experiment import digest
from finance_ai.form4_forward import clients
from finance_ai.leadership_forward import evaluate, refresh_registered
from finance_ai.timeutils import utc_now, parse_timestamp

NAME = "revision-pair-20261218"
FUNDS = ("DRI", "WGO", "SPY", "XLY")
PIN = "df132fe3ca14e7f83caa83964a013bee4459895206b385d43840a75169480a9e"
DRI = ("0000940944-26-000032", "0000940944-26-000079")


def darden(text):
    header, = list(re.finditer(r"^Fiscal (20\d\d) Financial Outlook\s*$", text, re.M))
    block = text[header.end():].split("Investor Conference Call")[0][:1000]
    if not re.search(r"full year financial outlook for fiscal "+header[1]+r"\b", block, re.I):
        raise ValueError("Outlook year mismatch")
    pattern = (r"diluted net earnings per share from continuing operations of "
               r"\$(\d+\.\d\d) to \$(\d+\.\d\d)(?=\.?\s|\.?$)")
    bounds, = re.findall(pattern, block, re.I)
    low, high = map(Decimal, bounds)
    if not 0 < low <= high:
        raise ValueError("Invalid range")
    return header[1], (low+high)/2


def score(days, prices, bps):
    def net(s, fee):
        return prices[s][days[-1]]["c"]/prices[s][days[0]]["o"]*(10000-fee)/(10000+fee)-1
    returns = {s:net(s,bps) for s in FUNDS}
    gaps = {s:returns["DRI"]-returns[s] for s in FUNDS[1:]}
    stress = {s:net("DRI",50)-returns[s] for s in FUNDS[1:]}
    return dict(returns=returns, excess=gaps, stress_excess=stress,
                passed=len(days)==5 and min(stress.values())>0)


def register():
    rows = [archive(key,cik) for keys,cik in [(DRI,940944),(KEYS,107687)] for key in keys]
    texts = [r["exhibits"][0]["text"] for r in rows]
    year, old = darden(texts[0])
    new_year, new = darden(texts[1])
    before, after, _ = changes(*texts[2:])["reported_eps"]
    if year != new_year or not new > old or not after < before:
        raise ValueError("Unexpected revision")
    plan = dict(first="2026-12-21", last="2026-12-28", sessions=5, feed="sip", orders=False,
                bps=10, documents={r["key"]:r["sha"] for r in rows},
                midpoints=list(map(str,[old,new,before,after])),
                rule="DRI beats WGO, SPY and XLY from first adjusted open to fifth close at 10 bp per fill, including stress at 50 bp for DRI alone.")
    broker, market = clients()
    calendar = broker.calendar(plan["first"],plan["last"])
    clock = parse_timestamp(broker.clock()["timestamp"])
    now = utc_now()
    if abs((clock-now).total_seconds())>30 or any(parse_timestamp(r["observed"])>now for r in rows):
        raise ValueError("Clock mismatch")
    print(plan["midpoints"],evaluate(plan,calendar,Path("research_runs")/NAME,market,
                                    max(clock,now),funds=FUNDS,score=score))


def refresh():
    source = load(Path(__file__).with_name("revision_pair_registration.json"))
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
