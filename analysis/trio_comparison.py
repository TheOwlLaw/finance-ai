"""Three-fund momentum versus passive exposure, fixed dates and no order access."""
from pathlib import Path
from statistics import median

from analysis.volatility_sizing import calls, early, recent, read, simulate
from finance_ai.afternoon_breadth import load
from finance_ai.strategy_experiment import normalize_bars, choose_target

TRIO = ("SPY","QQQ","GLD")


def hold(days,bars,symbols,bps):
    if not symbols or len(set(symbols)) != len(symbols) or not 0 <= bps < 10000:
        raise ValueError("Invalid fixed allocation")
    fee = bps/10000
    shares = {s:1/(len(symbols)*bars[s][days[0]]["o"]*(1+fee)) for s in symbols}
    peak, dd = 1., 0.
    for day in days:
        value = sum(q*bars[s][day]["c"] for s,q in shares.items())
        if day == days[-1]:
            value *= 1-fee
        peak = max(peak,value)
        dd = min(dd,value/peak-1)
    return value-1, dd


def blocks(grid,bars,length=63):
    if length < 1 or grid != sorted(set(grid)):
        raise ValueError("Invalid horizon or calendar")
    for i in range(0,len(grid)-length+1,length):
        days = grid[i:i+length]
        spy = hold(days,bars,["SPY"],10)[0]
        fixed = hold(days,bars,TRIO,10)[0]
        yield days[0],100*(fixed-spy)


def compare(days,bars,strategy):
    full = dict(calls(days,bars,strategy))
    small = dict(calls(days,bars,dict(strategy,symbols=TRIO)))
    grid = [d for d in full if d >= "2007"]
    step = strategy["rebalance_sessions"]
    gaps = [gap for _,gap in blocks(grid,bars)]
    print("63 sessions",len(gaps),"wins",sum(v>0 for v in gaps),
          "median gap",median(gaps),"worst",min(gaps))
    for fee in (10,30):
        runs = []
        for offset in range(step):
            window = grid[offset:offset+step*((len(grid)-offset)//step)]
            def rotate(picks):
                schedule = {d:(picks[d][0],float(bool(picks[d][0]))) for d in window[::step]}
                return simulate(window,bars,schedule,fee)
            runs.append(dict(trio=rotate(small),original=rotate(full),fixed=hold(window,bars,TRIO,fee),
                             **{s:hold(window,bars,[s],fee) for s in TRIO}))
        print(grid[0],grid[-1],fee)
        for key in runs[0]:
            print(key,*(round(100*median(r[key][i] for r in runs),2) for i in (0,1)),
                  "wins vs SPY",sum(r[key][0]>r["SPY"][0] for r in runs),
                  "wins vs fixed",sum(r[key][0]>r["fixed"][0] for r in runs))


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for days,bars in (early(strategy["symbols"]),recent(strategy)):
        compare(days,bars,strategy)
    p = load(Path("research_runs/cross-market-shadow-v1/2026-12-24.json"))
    days,bars = normalize_bars(p["bars"],strategy["symbols"],"SPY")
    closes = {s:[bars[s][d]["c"] for d in days] for s in TRIO}
    print(days[-1],choose_target(closes,dict(strategy,symbols=TRIO)))
