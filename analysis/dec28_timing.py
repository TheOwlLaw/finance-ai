"""Timing diagnostic only. Historical snapshots before the December 29 open."""
from datetime import datetime
from pathlib import Path
from statistics import median
import sys

from analysis.form4_midmorning import latest, normalize
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.form4_liquidity import inspect
from finance_ai.strategy_experiment import NY
from finance_ai.timeutils import parse_timestamp

NAMES = ("MITT", "XRN", "UA", "UAA", "UTI")
TIMES = ("09:35", "10:30", "12:00")
ROOT = Path("research_runs/dec28-quote-timing")


def snapshot(market, day, clock, *, names=NAMES, root=ROOT):
    when = datetime.fromisoformat(day + "T" + clock).replace(tzinfo=NY)
    path = root / when.strftime("%Y%m%d-%H%M.json")
    if not path.exists():
        raw = latest(market, when, names)
        store(path, dict(time=when.isoformat(), feed="sip", raw=raw))
    data = load(path)
    if data["time"] != when.isoformat() or data["feed"] != "sip":
        raise ValueError("Wrong quote sample")
    if any(not 0 < (when-parse_timestamp(q["t"])).total_seconds() <= 15
           for q in data["raw"].values()):
        raise ValueError("Stale quote")
    return {s:normalize(data["raw"].get(s)) for s in (*names, "SPY")}


def compare(symbol, first, later):
    spread, ok = inspect(later[symbol], later["SPY"])
    passed = ok and inspect(later["SPY"], later["SPY"])[1]
    for point in (first, later):
        q, spy = point[symbol], point["SPY"]
        if ("error" in q or "error" in spy or
                abs((parse_timestamp(q["time"])-parse_timestamp(spy["time"])).total_seconds()) > 5):
            return spread, passed, None
    def relative(point):
        return point[symbol]["ask"]/point["SPY"]["ask"]
    return spread, passed, 10000*(relative(later)/relative(first)-1)


def main(earlier=False):
    broker, market = clients()
    ROOT.mkdir(parents=True, exist_ok=True)
    days = broker.calendar("2026-12-21", "2026-12-28")
    if earlier:
        days = broker.calendar("2026-11-12", "2026-12-18")[-20:]
    times = TIMES[:2] if earlier else TIMES
    if len(days) != (20 if earlier else 5) or any(d["close"] <= times[-1] for d in days):
        raise ValueError("Unexpected calendar")
    print(days[0]["date"], days[-1]["date"], flush=True)
    samples = [[snapshot(market,d["date"],t) for t in times] for d in days]
    for i in range(1, len(times)):
        daily = [[compare(s, day[0], day[i])[2] for s in NAMES] for day in samples]
        complete = [median(values) for values in daily if None not in values]
        print(times[i], "complete days", len(complete), "cheaper median", sum(v<0 for v in complete))
    for s in NAMES:
        for i,t in enumerate(times):
            rows = [compare(s, day[0], day[i]) for day in samples]
            spreads = [v for v,_,_ in rows if v is not None]
            gaps = [v for _,_,v in rows if v is not None]
            print(s,t,"spreads",len(spreads),round(median(spreads),2) if spreads else None,
                  "passed",sum(ok for _,ok,_ in rows),"paired",len(gaps),
                  "relative ask change",round(median(gaps),2) if gaps else None,
                  "cheaper",sum(g<0 for g in gaps))


if __name__ == "__main__":
    main("--earlier" in sys.argv)
