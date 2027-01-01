"""Secondary GLNG observations, separate from registered adjusted-bar score."""
from datetime import timedelta
from pathlib import Path
import sys
from time import sleep
from analysis.form4_midmorning import latest, normalize
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.glng_report import FUNDS, PIN, NAME
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import utc_now
from finance_ai.quote_comparison import measure, validate
from finance_ai.form4_liquidity import inspect


def point(market, when):
    folder = Path("research_runs") / NAME / "quotes"
    folder.mkdir(exist_ok=True, parents=True)
    path = folder / when.strftime("%Y%m%d-%H%M.json")
    if not path.exists():
        raw = latest(market, when, ["GLNG", "XLE"])
        store(path, dict(when=when.isoformat(), observed=utc_now().isoformat(),
                         feed="sip", quotes={s:normalize(raw.get(s)) for s in FUNDS}))
    return validate(load(path), when, utc_now(), FUNDS)


def refresh():
    reg = load(Path(__file__).with_name("glng_pair_registration.json"))
    if digest(reg) != PIN:
        raise ValueError("Changed calendar")
    calendar = reg["calendar"]
    due = [d for d in calendar if stamp(d,"close")+timedelta(minutes=11) <= utc_now()]
    if not due:
        return False
    _, market = clients()
    entry = stamp(calendar[0],"open") + timedelta(minutes=5)
    first = point(market,entry)
    print(entry, first, inspect(first["GLNG"], first["SPY"]))
    for session in due:
        end = stamp(session,"close") - timedelta(minutes=5)
        last = point(market,end)
        print(end, inspect(last["GLNG"],last["SPY"]),measure(first,last,FUNDS))
    return len(due) == len(calendar)


if __name__ == "__main__":
    while True:
        try:
            if refresh():
                break
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(type(exc).__name__, flush=True)
        if "--watch" not in sys.argv:
            break
        sys.stdout.flush()
        sleep(900)
