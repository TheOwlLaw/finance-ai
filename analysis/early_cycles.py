"""Earlier-cycle check with Yahoo Finance daily history and an Alpaca calendar."""
from datetime import datetime
import json
from math import isfinite
from statistics import median
from time import sleep
from urllib.request import Request, urlopen

from analysis.dbc_context import events, nonoverlapping, panel, Path, read, summarize
from analysis.expiry_veto import decisions, simulate
from finance_ai.afternoon_breadth import load, store
from finance_ai.form4_forward import clients
from finance_ai.strategy_experiment import NY

ROOT = Path("research_runs/early-cycles")
START = "2006-02-06"


def convert(symbol, row, days, start=START):
    if row["meta"]["symbol"] != symbol or row["meta"]["currency"] != "USD":
        raise ValueError(symbol)
    q, = row["indicators"]["quote"]
    adj, = row["indicators"]["adjclose"]
    result = {}
    for t, o, c, a in zip(row["timestamp"], q["open"], q["close"], adj["adjclose"], strict=True):
        day = datetime.fromtimestamp(t, NY).date().isoformat()
        if day < start:
            continue
        if day in result or not all(x and isfinite(x) and x > 0 for x in (o, c, a)):
            raise ValueError((symbol, day))
        result[day] = dict(o=o * a / c, c=a)
    if list(result) != days:
        raise ValueError((symbol, sorted(set(result) ^ set(days))[:10]))
    return result


def history(symbols):
    ROOT.mkdir(exist_ok=True)
    cal = ROOT / "calendar.json"
    if not cal.exists():
        store(cal, [r["date"] for r in clients()[0].calendar(START, "2016-12-31")])
    days = load(cal)
    bars = {}
    for s in symbols:
        path = ROOT / (s + ".json")
        if not path.exists():
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=1136073600&period2=1483228800&interval=1d"
            with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as response:
                row, = json.load(response)["chart"]["result"]
            store(path, row)
            sleep(0.6)
        bars[s] = convert(s, load(path), days)
    return days, bars


def main():
    strategy = read("config/paper_trial_v1.json")["strategy"]
    symbols = strategy["symbols"]
    days, bars = history(symbols)
    check, reference, _ = panel(Path("research_runs/dollar-filter-v1"), symbols)
    overlap = [d for d in check if d < "2017"]
    for s in symbols:
        def ratio(d):
            return bars[s][d]["c"] / reference[s][d]["c"]
        gaps = [abs(ratio(b)/ratio(a)-1)*10000 for a,b in zip(overlap, overlap[1:])]
        print(s, "2016 daily return gap bp median/max", round(median(gaps), 3), round(max(gaps), 3))
    early = [d for d in days if d < "2016"]
    rows = list(events(early, bars, strategy))
    for subset in ([r for r in rows if r[0] == "sole positive"], rows):
        print("DBC", len(subset), summarize(list(nonoverlapping(subset))))
    print("2016 entry matches available through year end",
          sum(r[0] == "sole positive" and r[1] >= "2016" for r in events(days, bars, strategy)))
    entries = decisions(days, bars, strategy)
    for start, stop in (("2006", "2016"), ("2006", "2009"), ("2009", "2016")):
        compare([d for d in entries if start <= d < stop], entries, bars)


    for timeline, data, start, stop in [(days, bars, "2007", "2016"), (check, reference, "2017", "2023"),
                                        (check, reference, "2023", "2027")]:
        picks = decisions(timeline, data, strategy)
        sample = [d for d in timeline[200:] if start <= d < stop]
        hybrid = trend(timeline, data, picks)
        for cost in (10, 30):
            runs = [simulate(sample[k:], data, {d: hybrid[d] for d in sample[k::21]}, cost) for k in range(21)]
            base = [simulate(sample[k:], data, {d: picks[d] for d in sample[k::21]}, cost) for k in range(21)]
            print("trend", start, cost, "wins vs SPY/base",
                  sum(r["base"]["net"] > r["spy"]["net"] for r in runs),
                  sum(r["base"]["net"] > b["base"]["net"] for r,b in zip(runs,base)),
                  "median excess pp vs SPY", round(100*median(r["base"]["net"]-r["spy"]["net"] for r in runs),2))


def trend(days, bars, entries):
    prices = [bars["SPY"][d]["c"] for d in days]
    return {days[i]: ("SPY", False) if prices[i-1] > sum(prices[i-200:i])/200 else entries[days[i]]
            for i in range(200, len(days))}


def compare(sample, entries, bars):
    for cost in (10, 30):
        runs = [simulate(sample[k:], bars, {d: entries[d] for d in sample[k::21]}, cost) for k in range(21)]
        print(sample[0], sample[-1], cost, "wins", sum(r["base"]["net"] > r["spy"]["net"] for r in runs))
        for name in ("base", "spy"):
            print(name, [round(100*median(r[name][key] for r in runs), 2) for key in ("net", "drawdown")])


if __name__ == "__main__":
    main()
