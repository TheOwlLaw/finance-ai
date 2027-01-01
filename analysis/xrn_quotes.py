"""Forward quote study for XRN. Run this commit before the first observation."""
from datetime import timedelta
from time import sleep
import sys

from analysis.form4_midmorning import latest, normalize
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.xrn_report import ENTRY, EXIT, ROOT, SYMBOLS, measure, validate
from finance_ai.timeutils import utc_now

def point(market, when):
    path = ROOT / when.strftime("%Y%m%d-%H%M.json")
    if not path.exists():
        raw = latest(market, when, SYMBOLS[:2])
        store(path, dict(when=when.isoformat(), observed=utc_now().isoformat(),
                         feed="sip", quotes={s: normalize(raw.get(s)) for s in SYMBOLS}))
    data = load(path)
    return validate(data, when, utc_now())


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
