"""Unlevered position sizing with trailing SPY volatility as a ceiling."""
from math import isfinite
from statistics import median, stdev
from pathlib import Path

from analysis.leader_lag import calls, early, recent, read
from finance_ai.afternoon_breadth import load
from finance_ai.strategy_experiment import normalize_bars, choose_target


def weight(days, bars, symbol):
    if not symbol:
        return 0.
    if len(days) != 22 or sorted(set(days)) != days:
        raise ValueError("Expected 22 consecutive panel dates")
    def risk(s):
        values = [bars[s][d]["c"] for d in days]
        if not all(isfinite(v) and v>0 for v in values):
            raise ValueError("Invalid close")
        return stdev(b/a-1 for a,b in zip(values,values[1:]))
    asset = risk(symbol)
    return min(1., risk("SPY")/asset) if asset else 1.


def simulate(days, bars, schedule, bps, *, closes=None):
    if not days or days[0] not in schedule or not 0 <= bps < 10000:
        raise ValueError("Invalid schedule or fee")
    cash, units, held, peak, drawdown = 1., 0., None, 1., 0.
    fee = bps/10000
    for day in days:
        if day in schedule:
            symbol, w = schedule[day]
            if not 0 <= w <= 1 or (not symbol and w):
                raise ValueError("Unfunded allocation")
            if held and held != symbol:
                cash += units*bars[held][day]["o"]*(1-fee)
                units = 0.
            held = symbol
            if held:
                price = bars[held][day]["o"]
                invested = units*price
                gap = w*(cash+invested)-invested
                # Solve for target weight after paying costs only on traded notional.
                change = gap/(1+w*fee if gap>=0 else 1-w*fee)
                units += change/price
                cash -= change+abs(change)*fee
                if min(cash,units)<-1e-9:
                    raise ValueError("Leverage or short exposure")
        if closes is not None:
            closes.append(cash + (units*bars[held][day]["c"] if held else 0))
        value = cash + (units*bars[held][day]["c"]*(1-fee*(day==days[-1])) if held else 0)
        peak = max(peak,value)
        drawdown = min(drawdown,value/peak-1)
    return value-1, drawdown


def panel(days,bars,strategy):
    picks = dict(calls(days,bars,strategy))
    grid = [d for d in picks if d >= "2007"]
    weights = {d:weight(days[i-22:i],bars,picks[d][0]) for i,d in enumerate(days) if d in picks}
    step = strategy["rebalance_sessions"]
    for bps in (10,30):
        results = []
        for offset in range(step):
            window = grid[offset:offset+step*((len(grid)-offset)//step)]
            def rule(kind):
                if kind == "spy":
                    return {window[0]:("SPY",1.)}
                return {d:(picks[d][0], weights[d] if kind=="scaled" else
                           (kind if picks[d][0] else 0)) for d in window[::step]}
            results.append([simulate(window,bars,rule(k),bps) for k in ("scaled",1.,.75,"spy")])
        print(grid[0],grid[-1],bps)
        for i,name in enumerate(("scaled","base","fixed75","spy")):
            print(name, "median return and drawdown", [round(100*median(r[i][j] for r in results),2) for j in (0,1)],
                  "scaled wins",sum(r[0][0]>r[i][0] for r in results),
                  "shallower",sum(r[0][1]>r[i][1] for r in results))


if __name__ == "__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for days, bars in (early(strategy["symbols"]), recent(strategy)):
        panel(days,bars,strategy)
    p = load(Path("research_runs/cross-market-shadow-v1/2026-12-24.json"))
    days,bars = normalize_bars(p["bars"],strategy["symbols"],"SPY")
    target = choose_target({s:[bars[s][d]["c"] for d in days] for s in strategy["symbols"]},strategy)
    print(days[-1],target,weight(days[-22:],bars,target))
