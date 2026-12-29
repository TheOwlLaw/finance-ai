"""Test if commodities gaining on equity down days improves relative momentum."""
from math import isfinite, log
from statistics import median

from analysis.dbc_ridge import panel
from analysis.leader_lag import early, read, simulate


def signal(spy, dbc):
    if len(spy)!=64 or len(dbc)!=64 or not all(isfinite(x) and x>0 for x in [*spy,*dbc]):
        raise ValueError("Need 64 positive paired closes")
    down = [log(d/c) for a,b,c,d in zip(spy,spy[1:],dbc,dbc[1:]) if b<a]
    relative = log(dbc[-1]/dbc[0])-log(spy[-1]/spy[0])
    return relative, sum(down), len(down)


def history(days,bars,i):
    if not 64<=i<=len(days):
        raise ValueError("Insufficient history")
    return signal(*[[bars[s][d]["c"] for d in days[i-64:i]] for s in ("SPY","DBC")])


def compare(days,bars,signals,bps,leaders=None):
    results = []
    for offset in range(21):
        grid = days[offset:offset+21*((len(days)-offset)//21)]
        plain, gated = {}, {}
        for d in grid[::21]:
            relative,down,_ = signals[d]
            plain[d] = ("DBC" if relative>0 else "SPY", False)
            gated[d] = ("DBC" if relative>0 and down>0 else "SPY", False)
            if leaders is not None:
                pick = leaders[d]
                plain[d] = (pick, False)
                gated[d] = ("SPY" if pick=="DBC" and down<=0 else pick, False)
        a = simulate(grid,bars,plain,bps)["base"]
        run = simulate(grid,bars,gated,bps)
        b,s = run["base"],run["spy"]
        results.append((100*(b["net"]-s["net"]),100*(b["net"]-a["net"]),
                        100*(b["drawdown"]-s["drawdown"]),b["trades"],
                        sum(gated[d]!=plain[d] for d in gated)))
    return [round(median(col),2) for col in zip(*results)], [sum(v[i]>1e-8 for v in results) for i in (0,1)]


if __name__=="__main__":
    from finance_ai.strategy_experiment import choose_target
    plan = read("config/paper_trial_v1.json")["strategy"]
    names = plan["symbols"]
    for days,bars in (early(names),panel(names)):
        signals = {days[i]:history(days,bars,i) for i in range(64,len(days))}
        def leader(i):
            return choose_target({s:[bars[s][d]["c"] for d in days[i-127:i]] for s in names},plan)
        leaders = {days[i]:leader(i) for i in range(127,len(days))}
        print(days[-1],history(days,bars,len(days)),leader(len(days)))
        for start,end in [("2006","2017"),("2017","2023"),("2023","2027"),("2026","2027")]:
            grid = [d for d in signals if start<=d<end]
            if grid:
                for cost in (10,30):
                    print(grid[0],grid[-1],cost,compare(grid,bars,signals,cost))
                    trial = [d for d in grid if d in leaders]
                    print("override",trial[0],compare(trial,bars,signals,cost,leaders))
