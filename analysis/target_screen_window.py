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
from finance_ai.target_screen import START, THROUGH, download, signals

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
    results = {}
    for key, rows in groups.items():
        result = replay(rows, day, minutes, daily, sectors=True)
        # Undo the stock cost factor on gross growth, never on an excess return.
        result["cost_pp"] = 100*(1-.999/1.001)*mean(
            daily_prices(daily[row["symbol"]])[date]["c"]/float(bar["o"])
            for row in rows for bar in minutes[row["symbol"]])
        results[key] = result
    return results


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
    return run_window(folder, market, calendar, calls)


def earlier():
    folder = Path("research_runs/target-window-sep-oct-2026")
    folder.mkdir(exist_ok=True, parents=True)
    plan = json.loads(Path("config/issuer_headline_v2.json").read_bytes())
    broker, market = clients()
    start, end = "2026-09-01", "2026-11-01"
    calendar = cached(folder/"calendar.json", lambda: broker.calendar(start, "2026-11-04"))
    rows = cached(folder/"news.json", lambda: download(market, plan, start=start, end=end))
    calls = signals(rows, plan, calendar, start=start, end=end)
    # A Friday report can first qualify in November. Keep those outcomes out.
    eligible = {k:v for k,v in calls.items() if start <= k[0] < end}
    print("news", len(rows), digest(rows), "calls", len(eligible), "excluded", len(calls)-len(eligible), flush=True)
    if not eligible:
        raise ValueError("No earlier observations")
    return run_window(folder, market, calendar, eligible)


def run_window(folder, market, calendar, calls):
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
            summary["before_cost_pp"] = summary["average_pp"] + mean(r["cost_pp"] for r in records)
            averages = [mean(r["window_pp"]) for r in sample]
            summary["best_fixed_minute_pp"] = max(map(mean, zip(*(r["window_pp"] for r in sample))))
            if len(averages)>1:
                summary["excluding_best_pp"] = mean(sorted(averages)[:-1])
                summary["excluding_worst_pp"] = mean(sorted(averages)[1:])
            print(label, summary)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--earlier", action="store_true")
    if parser.parse_args().earlier:
        earlier()
    else:
        run()
