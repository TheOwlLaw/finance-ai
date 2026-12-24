"""Historical timing sensitivity on the November analyst screen. No ledger writes."""
from collections import defaultdict
from datetime import timedelta
import json
from pathlib import Path
from statistics import mean

from analysis.target_delay import replay, summarize
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.headline_study import SECTORS
from finance_ai.insider_experiment import daily_prices
from finance_ai.leadership_forward import stamp
from finance_ai.strategy_experiment import digest
from finance_ai.target_screen import START, THROUGH, signals

NEWS = "a92083bf6fb09196bc82c8fc6a480f29a032e6b69e5a9ffc546977dfba1a631c"


def cached(path, fetch):
    if not path.exists():
        store(path, dict(data=fetch()))
    return load(path)["data"]


def evaluate(day, calls, minutes, daily):
    groups = defaultdict(list)
    date = day["date"]
    for (session, symbol), (ready, _, direction) in calls.items():
        if session != date:
            continue
        bars = {s: daily_prices(daily[s])[date] for s in (symbol, "SPY")}
        stock, spy = bars[symbol], bars["SPY"]
        excess = stock["c"]*.999/(stock["o"]*1.001) - spy["c"]/spy["o"]
        groups[direction].append(dict(symbol=symbol, session=date,
            closing=stamp(day, "close").isoformat(), recorded=(ready-timedelta(minutes=15)).isoformat(),
            evidence=json.dumps(dict(bars=bars)), excess=excess))
    return {key: replay(rows, day, minutes, daily, sectors=True) for key, rows in groups.items()}


def run():
    folder = Path("research_runs/target-screen-window")
    folder.mkdir(exist_ok=True, parents=True)
    plan = json.loads(Path("config/issuer_headline_v2.json").read_bytes())
    rows = json.loads(Path("research_runs/target-delay-screen-v1/news.json").read_bytes())["rows"]
    if digest(rows) != NEWS:
        raise ValueError("Different historical news snapshot")
    broker, market = clients()
    calendar = cached(folder/"calendar.json", lambda: broker.calendar(START, THROUGH))
    calls = signals(rows, plan, calendar)
    days = {d["date"]:d for d in calendar}
    results = defaultdict(list)
    for date in sorted({d for d,s in calls}):
        day = days[date]
        names = {s for d,s in calls if d == date}
        symbols = sorted(names | {"SPY"} | {SECTORS[s] for s in names})
        start = stamp(day, "open")+timedelta(minutes=5)
        end = start+timedelta(minutes=10, seconds=-1)
        path = folder/(date+"-"+digest(symbols)[:12]+".json")
        data = cached(path, lambda: dict(
            minutes=market.adjusted_minutes_batch(symbols, start.isoformat(), end.isoformat()),
            daily=market.daily_bars_batch(symbols, date, stamp(day, "close").isoformat())))
        for direction, result in evaluate(day, calls, **data).items():
            results[direction].append(result)
    for direction, records in results.items():
        print(direction, sum(len(r["symbols"]) for r in records))
        for label, sample in (("SPY", records), ("sector", [r["sector_relative"] for r in records])):
            summary = summarize(sample)
            averages = [mean(r["window_pp"]) for r in sample]
            summary["best_fixed_minute_pp"] = max(map(mean, zip(*(r["window_pp"] for r in sample))))
            if len(averages)>1:
                summary["excluding_best_pp"] = mean(sorted(averages)[:-1])
                summary["excluding_worst_pp"] = mean(sorted(averages)[1:])
            print(label, summary)


if __name__ == "__main__":
    run()
