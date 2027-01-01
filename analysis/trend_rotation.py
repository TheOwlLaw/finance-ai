"""Stay with SPY above its 200-session mean. Otherwise use paper rotation."""
from math import isfinite
from statistics import mean, median
from analysis.breadth_replay import inputs
from analysis.breadth_turnover import held
from analysis.leader_lag import early, choose_target


def pick(days,bars,strategy):
    if len(days)!=200 or days!=sorted(set(days)):
        raise ValueError("Expected 200 completed sessions")
    closes = [bars["SPY"][d]["c"] for d in days]
    if not all(isfinite(v) and v>0 for v in closes):
        raise ValueError("Bad price")
    history = {s:[bars[s][d]["c"] for d in days[-127:]] for s in strategy["symbols"]}
    base = choose_target(history,strategy)
    avg = mean(closes)
    return dict(rotation=base,filtered="SPY" if closes[-1]>avg else base,
                benchmark="SPY",distance=100*(closes[-1]/avg-1))


def periods(days,bars,strategy):
    for i in range(200,len(days)-21):
        decision = pick(days[i-200:i],bars,strategy)
        growth = {s:bars[s][days[i+21]]["o"]/bars[s][days[i]]["o"] for s in strategy["symbols"]}
        yield days[i][:10],days[i+21][:10],decision,growth


def evaluate(rows,fee,exclude=None):
    paths = []
    for offset in range(21):
        block = rows[offset::21]
        if not block or any(x[1]!=y[0] for x,y in zip(block,block[1:])):
            raise ValueError("Broken schedule")
        results = held([(p,{s:1 for s in g} if exclude in (a[:4],b[:4]) else g)
                        for a,b,p,g in block],fee)
        f,r,s = [results[k][0] for k in ("filtered","rotation","benchmark")]
        paths.append((f-s,f-r,results["filtered"][1]))
    return [(round(min(x),2),round(median(x),2),round(max(x),2),sum(v>1e-9 for v in x))
            for x in zip(*paths)]


def drawdown(block,days,bars,key,fee):
    index = {d[:10]:i for i,d in enumerate(days)}
    value = high = 1.
    worst = 0.
    last = None
    cost = fee/10000
    for a,b,p,g in block:
        symbol = p[key]
        if last!=symbol:
            if last:
                value *= 1-cost
            if symbol:
                value /= 1+cost
        if symbol:
            prices = bars[symbol]
            entry = prices[days[index[a]]]["o"]
            for d in days[index[a]:index[b]]:
                close = value*prices[d]["c"]/entry
                high = max(high,close)
                worst = min(worst,close/high-1)
            value *= g[symbol]
        else:
            worst = min(worst,value/high-1)
        last = symbol
    final = value*(1-cost if last else 1)
    return 100*min(worst,final/high-1),100*(final-1)


def risk(rows,days,bars):
    data = []
    for offset in range(21):
        block = rows[offset::21]
        expected = held([(p,g) for a,b,p,g in block],10)
        losses = []
        for key in ("filtered","rotation","benchmark"):
            dd,ret = drawdown(block,days,bars,key,10)
            if abs(expected[key][0]-ret)>1e-7:
                raise ValueError("Return mismatch")
            losses.append(dd)
        data.append(losses)
    return [round(median(x),2) for x in zip(*data)],sum(f>s for f,r,s in data)


def main():
    reg,days,bars = inputs()
    strategy = reg["strategy"]
    print(days[-1],pick(days[-200:],bars,strategy))
    prior = early(strategy["symbols"])
    old = list(periods(*prior,strategy))
    current = list(periods(days,bars,strategy))
    for series,first,last in [(old,"2006","2015"),(current,"2016","2021"),
                              (current,"2022","2026"),(current,"2016","2026")]:
        rows = [r for r in series if first<=r[0][:4]<=r[1][:4]<=last]
        print("Drawdowns",risk(rows,*(prior if series is old else (days,bars))))
        for fee in (10,30):
            print(rows[0][0],rows[-1][1],fee,evaluate(rows,fee))
            if first=="2022":
                print("No 2025 returns",evaluate(rows,fee,"2025"))


if __name__=="__main__":
    main()
