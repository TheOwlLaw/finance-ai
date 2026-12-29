"""Attribute late purchase returns to prior sector co-movement. Research only."""
from datetime import timedelta
from statistics import correlation, mean, stdev

from analysis.purchase_window import clients, daily_prices, gaps, load, sample, stamp, store

FUNDS = "XLB XLC XLE XLF XLI XLK XLP XLRE XLU XLV XLY".split()
OFFSETS = (7, 9, 11)


def peer(days, prices, day, symbol, n, funds=FUNDS):
    if days != sorted(set(days)) or n < 2:
        raise ValueError("Invalid calendar or lookback")
    end = days.index(day)
    history = days[max(0,end-n-1):end]
    if len(history) != n+1 or any(d not in prices[symbol] for d in history):
        return None, "short history"

    def returns(s):
        return [prices[s][b]["c"]/prices[s][a]["c"]-1 for a,b in zip(history, history[1:])]
    base = returns("SPY")
    def excess(s):
        return [r-b for r,b in zip(returns(s),base)]
    stock = excess(symbol)
    if stdev(stock) == 0:
        return None, "constant"
    choices = []
    for fund in funds:
        moves = excess(fund)
        if stdev(moves) > 0:
            choices.append((correlation(stock,moves), fund))
    if not choices or max(choices)[0] <= 0:
        return None, "no positive match"
    strength, fund = max(choices)
    return fund, strength


def components(day, names, minutes, prices, peers):
    stocks = gaps(day,names,minutes,prices)
    funds = gaps(day,set(peers.values())-{None},minutes,prices)
    # Undo the stock-only fee in the gap helper for the frictionless peer.
    result = {}
    for s in names:
        f = peers[s]
        stock_pp = mean(stocks[s][i] for i in OFFSETS)
        fund_pp = 0.
        if f:
            spy_net = gaps(day,["SPY"],minutes,prices)["SPY"]
            fund_pp = mean((funds[f][i]-spy_net[i])*1.001/.999 for i in OFFSETS)
        result[s] = (stock_pp, fund_pp, stock_pp-fund_pp)
    return result


def run():
    root,key,source,groups = sample()
    path = root/("peers-"+key+".json")
    if not path.exists():
        broker, market = clients()
        if market.feed != "sip":
            raise ValueError("Expected SIP")
        days = [r["date"] for r in broker.calendar("2026-09-01","2026-12-24")]
        names = sorted(set(FUNDS+["SPY"]+sum(groups.values(),[])))
        raw = market.daily_bars_batch(names,days[0],days[-1]+"T23:59:59Z")
        store(path,dict(days=days,raw=raw))
    panel = load(path)
    prices = {s:daily_prices(v) for s,v in panel["raw"].items()}
    for n in (21,63):
        daily = []
        for day in source["calendar"]:
            d = day["date"]
            if d not in groups:
                continue
            names = groups[d]
            for s in names+["SPY"]:
                if prices[s][d]["c"] != daily_prices(source["raw"][s])[d]["c"]:
                    raise ValueError("Daily reference changed")
            matches = {s:peer(panel["days"],prices,d,s,n) for s in names}
            minutes = load(root/("window-"+key+"-"+d+".json"))["minutes"]
            file = root/("sector-minutes-"+key+"-"+d+".json")
            if not file.exists():
                market = clients()[1]
                if market.feed != "sip":
                    raise ValueError("Expected SIP")
                start = stamp(day,"open")+timedelta(minutes=5)
                data = market.adjusted_minutes_batch(FUNDS,start.isoformat(),
                                                      (start+timedelta(seconds=599)).isoformat())
                store(file,data)
            data = load(file)
            if set(data) != set(FUNDS):
                raise ValueError("Changed fund universe")
            values = components(day,names,{**minutes,**data},prices,{s:v[0] for s,v in matches.items()})
            daily.append(tuple(map(mean,zip(*values.values()))))
            print(n,d,{s:v[0] or v[1] for s,v in matches.items()},daily[-1])
        print(n,"Mean",tuple(map(mean,zip(*daily))))


if __name__ == "__main__":
    run()
