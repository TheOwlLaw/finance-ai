"""Forward quote study for XRN. Run this commit before the first observation."""
from datetime import datetime, timedelta
from pathlib import Path
from time import sleep
import sys

from analysis.form4_midmorning import latest, normalize
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.form4_liquidity import inspect
from finance_ai.strategy_experiment import NY
from finance_ai.timeutils import utc_now

ROOT = Path("research_runs/xrn-20261228")
SYMBOLS = ("XRN", "XLRE", "SPY")
ENTRY = datetime(2026, 12, 29, 9, 35, tzinfo=NY)
EXIT = datetime(2027, 1, 5, 15, 55, tzinfo=NY)


def measure(first, last):
    failed = [(side, s) for side, point in (("entry", first), ("exit", last))
              for s in SYMBOLS if not inspect(point[s], point["SPY"])[1]]
    if any("error" in p[s] for p in (first, last) for s in SYMBOLS):
        return dict(status="missing", failed=failed)
    net = {s: last[s]["bid"]/first[s]["ask"]-1 for s in SYMBOLS}
    def mid(q):
        return (q["bid"]+q["ask"])/2
    midpoint = {s: mid(last[s])/mid(first[s])-1 for s in SYMBOLS}
    excess = {s: net["XRN"]-net[s] for s in SYMBOLS[1:]}
    return dict(status="complete", failed=failed, returns=net, midpoint=midpoint,
                excess=excess, beat_both=min(excess.values()) > 0,
                passed=not failed and min(excess.values()) > 0)


def point(market, when):
    path = ROOT / when.strftime("%Y%m%d-%H%M.json")
    if not path.exists():
        raw = latest(market, when, SYMBOLS[:2])
        store(path, dict(when=when.isoformat(), observed=utc_now().isoformat(),
                         feed="sip", quotes={s: normalize(raw.get(s)) for s in SYMBOLS}))
    data = load(path)
    if data["when"] != when.isoformat() or data["feed"] != "sip":
        raise ValueError("Wrong quote archive")
    return data["quotes"]


def refresh():
    ROOT.mkdir(parents=True, exist_ok=True)
    broker, market = clients()
    calendar = broker.calendar("2026-12-29", "2027-01-05")
    if [d["date"] for d in calendar] != ["2026-12-29","2026-12-30","2026-12-31","2027-01-04","2027-01-05"]:
        raise ValueError("Session schedule changed")
    if utc_now() < ENTRY + timedelta(minutes=16):
        return dict(status="waiting")
    first = point(market, ENTRY)
    if utc_now() < EXIT + timedelta(minutes=16):
        return dict(status="tracking", entry=first)
    return measure(first, point(market, EXIT))


if __name__ == "__main__":
    while True:
        try:
            report = refresh()
            print(utc_now(), report, flush=True)
            if report["status"] in ("complete", "missing"):
                break
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now(), type(exc).__name__, flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(900)
