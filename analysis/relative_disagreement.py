"""Test SPY substitution on disagreement, with a fixed fund preference control."""
from statistics import mean, median
from analysis.relative_calibration import STEP, forecasts, initialize
from analysis.leader_lag import early, recent, read, calls
from analysis.volatility_sizing import simulate


def targets(symbol, probabilities, fixed):
    if symbol in (None,"SPY"):
        return (symbol,)*3
    return (symbol, "SPY" if max(probabilities)<.5 else symbol,
            "SPY" if fixed<.5 else symbol)


def main():
    strategy = read("config/paper_trial_v1.json")["strategy"]
    panels = early(strategy["symbols"]), recent(strategy)
    days,bars = panels[1]
    signals = dict(calls(days,bars,strategy))
    grid = list(signals)
    assert grid == days[127:]
    choices = {d:targets(s,(),0) for d,(s,_) in signals.items() if s in (None,"SPY")}
    for s in strategy["symbols"]:
        if s=="SPY":
            continue
        models,_,_ = initialize(s,panels)
        fixed = mean(m.predict(False)[s][1] for m in models)
        for day,(prob,_) in zip(grid,forecasts(models,days,bars,s)):
            if signals[day][0]==s:
                choices[day] = targets(s,prob,fixed)
    for fee in (10,30):
        results = []
        for offset in range(STEP):
            window = grid[offset:offset+STEP*((len(grid)-offset)//STEP)]
            schedules = [{d:(choices[d][k],float(bool(choices[d][k]))) for d in window[::STEP]}
                         for k in range(3)]
            schedules.append({window[0]:("SPY",1.)})
            results.append([simulate(window,bars,schedule,fee) for schedule in schedules])
        for i,name in enumerate(("momentum","both below half","fixed","SPY")):
            print(fee,name,[round(100*median(r[i][j] for r in results),2) for j in (0,1)],
                  "adaptive wins",sum(r[1][0]>r[i][0]+1e-10 for r in results))
    for symbol in (None,"DBC"):
        runs = [gaps_for(grid, choices, bars, k, symbol) for k in range(STEP)]
        for label,stat in (("count",len),("win fraction",lambda g:mean(x>0 for x in g)),
                           ("mean",mean),("median",median),("without best",lambda g:mean(sorted(g)[:-1]))):
            values = [stat(g) for g in runs if len(g)>1]
            print(symbol or "all",label,len(values),min(values),median(values),max(values))


def gaps_for(grid, choices, bars, offset, symbol):
    gaps = []
    for i in range(offset,len(grid)-STEP+1,STEP):
        d = grid[i]
        s,alt,_ = choices[d]
        if s==alt or (symbol and s!=symbol):
            continue
        def growth(t):
            return bars[t][grid[i+STEP-1]]["c"]/bars[t][d]["o"]
        gaps.append(100*(growth(s)-growth("SPY"))*9990/10010)
    return gaps


if __name__ == "__main__":
    main()
