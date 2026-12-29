"""Stress screen for disclosed insider buys using only pre-filing closes."""
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from math import ceil
from statistics import mean

from analysis.insider_overnight import ROOT, daily_prices, digest, json


def screen(stock, days, filing):
    end = bisect_left(days, filing)
    prior = days[max(0,end-21):end]
    if len(prior) < 21 or any(d not in stock for d in prior):
        return "unknown"
    moves = [abs(stock[b]["c"] / stock[a]["c"] - 1) for a,b in zip(prior,prior[1:])]
    return "jump" if max(moves) >= .10-1e-12 else "quiet"


def evaluate(rows, prices, horizon, fee):
    spy = prices["SPY"]
    days = sorted(spy)
    groups = defaultdict(dict)
    missing = Counter()
    factor = (10000-fee)/(10000+fee)
    for row in rows:
        filing, symbol = row["filing_date"], row["symbol"]
        stock = prices.get(symbol,{})
        label = screen(stock, days, filing)
        window = days[bisect_right(days,filing):][:horizon]
        if len(window)!=horizon or window[0] != row["entry_session"]:
            raise ValueError("Unexpected session")
        if any(d not in stock for d in window):
            missing[label] += 1
            continue
        def growth(bars):
            return bars[window[-1]]["c"]/bars[window[0]]["o"]
        gap = 100*(growth(stock)*factor-growth(spy))
        # Keep the skipped allocation in the benchmark. Do not redistribute.
        groups[window[0]][symbol] = (label,gap)
    counts = Counter()
    daily, exposures = [], []
    for group in groups.values():
        counts.update(label for label,_ in group.values())
        exposures.append(mean(label=='quiet' for label,_ in group.values()))
        daily.append((mean(g for _,g in group.values()),
                      mean(g if label=="quiet" else 0 for label,g in group.values())))
    exposure = mean(exposures)
    return counts, missing, [(a,b,a*exposure) for a,b in daily], exposure


def stats(gaps):
    n = ceil(len(gaps)/10)
    return tuple(round(x,3) for x in (mean(gaps),mean(sorted(gaps)[:n]),min(gaps)))


def main():
    study = json.loads((ROOT/"results.json").read_bytes())
    bars = {p.stem:json.loads(p.read_bytes())["bars"] for p in (ROOT/"prices").glob("*.json")}
    if digest(bars) != study["prices_hash"]:
        raise ValueError("Archive changed")
    prices = {s:daily_prices(data) for s,data in bars.items()}
    for period,cases in study["periods"].items():
        for horizon in (5,20):
            for fee in (10,30):
                counts, missing, daily, exposure = evaluate(cases["base"]["outcomes"],prices,horizon,fee)
                print(period,horizon,fee,round(exposure,4),len(daily),*map(stats,zip(*daily)),
                      "better/worse",sum(b>a for a,b,_ in daily),sum(b<a for a,b,_ in daily))


if __name__ == "__main__":
    main()
