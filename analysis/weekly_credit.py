"""Research only. Does weekly credit weakness help a six-month equity rule?"""
from statistics import median
from analysis.dbc_context import events, nonoverlapping, summarize
from urllib.request import Request, urlopen
import json

from analysis.early_cycles import ROOT, convert, history, load, store, read, clients, decisions, simulate
from finance_ai.strategy_experiment import normalize_bars


def older(symbols):
    days, bars = history(symbols)
    days = [d for d in days if "2007-07" <= d < "2017"]
    for s in ("HYG", "IEI"):
        path = ROOT / (s + ".json")
        if not path.exists():
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=1136073600&period2=1483228800&interval=1d"
            with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as response:
                row, = json.load(response)["chart"]["result"]
            store(path, row)
        bars[s] = convert(s, load(path), days, days[0])
    return days, bars


def recent(symbols):
    ROOT.mkdir(exist_ok=True)
    path = ROOT / "credit-20261218.json"
    names = symbols + ["HYG", "IEI"]
    if not path.exists():
        broker, market = clients()
        if market.feed != "sip":
            raise ValueError("Expected SIP")
        calendar = broker.calendar("2016-01-04", "2026-12-18")
        raw = market.daily_bars_batch(names, "2016-01-04", "2026-12-18T21:00:00Z")
        store(path, dict(calendar=[r["date"] for r in calendar], raw=raw))
    record = load(path)
    days, bars = normalize_bars(record["raw"], names, "SPY")
    if days != record["calendar"] or any(sorted(bars[s]) != days for s in names):
        raise ValueError("Incomplete daily history")
    return days, bars


def signal(days, bars, i):
    if not 126 <= i < len(days):
        raise ValueError("Insufficient history")
    def growth(s, n):
        return bars[s][days[i]]["c"] / bars[s][days[i-n]]["c"]
    return growth("SPY", 126)-1, growth("HYG", 5)/growth("IEI", 5)-1


def targets(pick, equity, credit):
    return (pick if equity < 0 else "SPY", pick if equity < 0 and credit < 0 else "SPY")


def evaluate(days, bars, strategy, windows):
    picks = decisions(days, bars, strategy)
    rules = {days[i+1]: targets(picks[days[i+1]][0], *signal(days, bars, i))
             for i in range(126, len(days)-1)}
    matches = [r for r in events(days, bars, strategy) if r[1] >= windows[0][0] and
               r[2] < windows[-1][1] and r[0] != "SPY positive"]
    for rising in (True, False):
        subset = [r for r in matches if (signal(days, bars, days.index(r[1])-1)[1] >= 0) == rising]
        print("DBC with SPY nonpositive", windows[0][0], "credit flat/up", rising,
              len(subset), summarize(list(nonoverlapping(subset))))
    for start, stop in windows:
        sample = [d for d in rules if start <= d < stop]
        for cost in (10, 30):
            rows = []
            for offset in range(21):
                runs = [simulate(sample[offset:], bars, {d: (rules[d][j], False)
                        for d in sample[offset::21]}, cost) for j in (0, 1)]
                rows.append((runs[0]["base"], runs[1]["base"], runs[0]["spy"]))
            print(start, stop, cost, "wins vs equity/SPY",
                  [sum(r[1]["net"] > r[j]["net"] + 1e-10 for r in rows) for j in (0, 2)],
                  "median equity/credit/SPY", [round(100*median(r[j]["net"] for r in rows), 2)
                                               for j in range(3)], flush=True)


def main():
    strategy = read("config/paper_trial_v1.json")["strategy"]
    days, bars = recent(strategy["symbols"])
    print(days[-1], signal(days, bars, len(days)-1), flush=True)
    evaluate(days, bars, strategy, [("2017","2023"), ("2023","2027")])
    evaluate(*older(strategy["symbols"]), strategy, [("2008","2009"), ("2009","2017")])


if __name__ == "__main__":
    main()
