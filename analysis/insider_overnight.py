"""Exploratory comparison of daily re-entry and continuous insider exposure."""
from bisect import bisect_right
from collections import defaultdict
from math import prod
from statistics import mean, median

from analysis.insider_strength import ROOT, daily_prices, digest, json


def compare(days, stock, spy, fee):
    if not days or sorted(set(days)) != days or not 0 <= fee < 10000:
        raise ValueError("Invalid sessions or fee")
    factor = (10000-fee)/(10000+fee)
    def hold(bars):
        return bars[days[-1]]["c"]/bars[days[0]]["o"]
    def daytime(bars):
        return prod(bars[d]["c"]/bars[d]["o"] for d in days)
    continuous = hold(stock)*factor
    intraday = daytime(stock)*factor**len(days)
    overnight = prod(stock[b]["o"]/stock[a]["c"] for a,b in zip(days,days[1:]))*factor**(len(days)-1)
    return (continuous-hold(spy), intraday-hold(spy),
            intraday-continuous, intraday-daytime(spy), overnight-hold(spy))


def evaluate(rows, prices, horizon, fee):
    spy = prices["SPY"]
    days = sorted(spy)
    groups = defaultdict(dict)
    for row in rows:
        i = bisect_right(days,row["filing_date"])
        window = days[i:i+horizon]
        if len(window) != horizon or window[0] != row["entry_session"]:
            raise ValueError("Unexpected filing window")
        symbol = row["symbol"]
        stock = prices.get(symbol,{})
        if any(d not in stock for d in window):
            continue
        groups[window[0]][symbol] = compare(window,stock,spy,fee)
    daily = [[mean(values) for values in zip(*group.values())] for group in groups.values()]
    return sum(map(len,groups.values())), daily


def main():
    study = json.loads((ROOT/"results.json").read_bytes())
    bars = {p.stem:json.loads(p.read_bytes())["bars"] for p in (ROOT/"prices").glob("*.json")}
    if digest(bars) != study["prices_hash"]:
        raise ValueError("Archive changed")
    prices = {s:daily_prices(data) for s,data in bars.items()}
    for period,cases in study["periods"].items():
        rows = cases["base"]["outcomes"]
        for horizon in (5,20):
            for fee in (0,10,cases["stress"]["one_way_cost_bps"]):
                n, daily = evaluate(rows,prices,horizon,fee)
                nights = sorted(r[4] for r in daily)
                print("overnight median, best, mean excluding top five, wins",
                      round(100*median(nights),3), round(100*nights[-1],3),
                      round(100*mean(nights[:-5]),3), sum(v>0 for v in nights))
                print(period,horizon,fee,len(rows),n,len(daily),
                      [round(mean(v)*100,3) for v in zip(*daily)],
                      "median change",round(median(r[2] for r in daily)*100,3),
                      "improved",sum(r[2]>0 for r in daily))


if __name__ == "__main__":
    main()
