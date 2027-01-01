"""Compare trailing risk sizing with full exposure on identical selector paths."""
from statistics import median
from analysis.selector_horizon import BLOCKS,calls,early,panel,read,votes,orders
from analysis.volatility_sizing import simulate,weight


def size(grid,bars,schedule,indices):
    result = {}
    for d,(symbol,_) in schedule.items():
        i = indices[d]
        if i<22 or grid[i]!=d:
            raise ValueError("Missing prior closes")
        result[d] = symbol,weight(grid[i-22:i],bars,symbol)
    return result


def replay(days,bars,plan,fee):
    strategy = plan["strategy"]
    length,step = plan["evaluation_sessions"],strategy["rebalance_sessions"]
    picks = dict(calls(days,bars,strategy))
    grid = [d for d in picks if d>="2007"]
    indices = {d:i for i,d in enumerate(grid)}
    daily = dict(votes(grid,bars,picks,step,fee))
    for i in range(BLOCKS*step+step-1,len(grid)-length+1):
        window = grid[i:i+length]
        raw = orders(grid,picks,daily,i,length,step)
        full = {d:(s,float(bool(s))) for d,(s,_) in raw.items()}
        scaled = size(grid,bars,raw,indices)
        def run(schedule):
            marks = []
            net,dd = simulate(window,bars,schedule,fee,closes=marks)
            return net,dd,min(marks)
        spy,qqq = [run({window[0]:(s,1)})[0] for s in ("SPY","QQQ")]
        yield run(full),run(scaled),spy,qqq


if __name__=="__main__":
    plan = read("config/paper_trial_v1.json")
    for source in (early,panel):
        days,bars = source(plan["strategy"]["symbols"])
        print(days[-1],weight(days[-22:],bars,"QQQ"))
        for fee in (10,30):
            rows = list(replay(days,bars,plan,fee))
            for i in (0,1):
                net,dd,floor = zip(*(r[i] for r in rows))
                gap = [100*(r[i][0]-r[2]) for r in rows]
                print(fee,i,len(rows),sum(x<=.75 for x in floor),
                      *[round(x,2) for x in (min(floor)*100,min(net)*100,min(dd)*100,
                      median(dd)*100,median(gap),100*sum(g>1e-9 for g in gap)/len(rows),
                      median(100*(r[i][0]-r[3]) for r in rows))])
