"""One frozen semiconductor attention forecast. No broker order calls."""
from datetime import timedelta
import json
from pathlib import Path
from statistics import median
from time import sleep
import sys

from analysis.chip_sector import ROOT, cycle, screen
from finance_ai.afternoon_breadth import store, load
from finance_ai.form4_forward import clients
from finance_ai.insider_experiment import daily_prices
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import parse_timestamp, utc_now

CALL = Path("analysis/sector_event_dec24.json")
SYMBOLS = ("SOXX", "SPY")
PIN = "3940a383602766a0ef86a4d9fa2b21e83f8dbb0229514f21ad2b8f1a57fc294d"


def gaps(raw, days):
    prices = {s: daily_prices(raw[s]) for s in SYMBOLS}
    if not days or any(sorted(p) != days for p in prices.values()):
        raise ValueError("Unexpected session coverage")
    def move(s, d):
        bar = prices[s][d]
        return bar["c"]/bar["o"] - 1
    return [100*abs(move("SOXX", d)-move("SPY", d)) for d in days]


def check():
    broker, market = clients()
    day, = broker.calendar("2026-12-24", "2026-12-24")
    if not CALL.exists() and "--watch" not in sys.argv and "--register" in sys.argv:
        report = cycle()
        days = [d["date"] for d in broker.calendar("2026-11-01", "2026-12-22")][-20:]
        raw = market.daily_bars_batch(SYMBOLS, days[0], days[-1]+"T23:59:59Z")
        now = utc_now()
        if (len(days) != 20 or not screen(report)["review_soxx"] or
                now >= stamp(day, "open")-timedelta(minutes=15)):
            raise ValueError("No eligible forecast")
        store(ROOT/"baseline.json", raw)
        store(CALL, dict(recorded=now.isoformat(), event=digest(report), day=day,
                         days=days, baseline=digest(raw), median_pp=median(gaps(raw, days)),
                         forecast="Absolute SOXX minus SPY open-to-close gap exceeds median"))
    call = load(CALL)
    if digest(call) != PIN:
        raise ValueError("Forecast changed")
    report = json.loads((ROOT/(call["event"]+".json")).read_text(encoding="utf8"))
    raw = load(ROOT/"baseline.json")
    now = parse_timestamp(broker.clock()["timestamp"])
    recorded = parse_timestamp(call["recorded"])
    if (digest(report) != call["event"] or not screen(report)["review_soxx"] or
            not parse_timestamp(report["observed"]) <= recorded < stamp(day, "open")-timedelta(minutes=15)
            or call["day"] != day or digest(raw) != call["baseline"] or
            median(gaps(raw, call["days"])) != call["median_pp"] or abs((utc_now()-now).total_seconds()) > 30):
        raise ValueError("Invalid event archive")
    due = stamp(day, "close")+timedelta(minutes=16)
    print(call["median_pp"], due.isoformat(), digest(call), flush=True)
    if now < due:
        return False
    path = ROOT/"outcome.json"
    if not path.exists():
        bars = market.daily_bars_batch(SYMBOLS, day["date"], stamp(day, "close").isoformat())
        gaps(bars, [day["date"]])
        store(path, dict(registration=digest(call), checked=now.isoformat(), raw=bars))
    result = load(path)
    if result["registration"] != digest(call) or not due <= parse_timestamp(result["checked"]) <= now:
        raise ValueError("Invalid measurement")
    gap, = gaps(result["raw"], [day["date"]])
    print(dict(absolute_pp=gap, above=gap > call["median_pp"]), flush=True)
    return True


if __name__ == "__main__":
    while True:
        try:
            if check():
                break
        except Exception as exc:
            if "--watch" not in sys.argv:
                raise
            print(utc_now().isoformat(), type(exc).__name__, flush=True)
        if "--watch" not in sys.argv:
            break
        sleep(900)
