"""Two independent sleeves with equal initial capital. Never rebalance between sleeves."""
from statistics import median
from analysis.selector_horizon import BLOCKS,calls,early,panel,read,votes,orders
from analysis.volatility_sizing import simulate


def blend(left,right):
    a,x = left
    b,y = right
    if not x or len(x)!=len(y):
        raise ValueError("Unmatched daily valuations")
    return (a+b)/2,[(u+v)/2 for u,v in zip(x,y)]


def metrics(book):
    net,marks = book
    peak = 1
    worst = 0
    for mark in [*marks[:-1],1+net]:
        peak = max(peak,mark)
        worst = min(worst,mark/peak-1)
    return 100*net,100*worst,min(marks)


def replay(days,bars,plan,fee):
    strategy = plan["strategy"]
    length,step = plan["evaluation_sessions"],strategy["rebalance_sessions"]
    picks = dict(calls(days,bars,strategy))
    grid = [d for d in picks if d>="2007"]
    daily = dict(votes(grid,bars,picks,step,fee))
    for i in range(BLOCKS*step+step-1,len(grid)-length+1):
        window = grid[i:i+length]
        raw = orders(grid,picks,daily,i,length,step)
        def run(schedule):
            marks = []
            net,_ = simulate(window,bars,schedule,fee,closes=marks)
            return net,marks
        spy,qqq = [run({window[0]:(s,1)}) for s in ("SPY","QQQ")]
        active = run({d:(s,float(bool(s))) for d,(s,_) in raw.items()})
        yield dict(SPY=metrics(spy),selector=metrics(active),
                   split=metrics(blend(spy,active)),passive=metrics(blend(spy,qqq)))


if __name__=="__main__":
    plan = read("config/paper_trial_v1.json")
    for source in (early,panel):
        days,bars = source(plan["strategy"]["symbols"])
        for fee in (10,30):
            rows = list(replay(days,bars,plan,fee))
            print(days[-1],fee,len(rows))
            grid = [d for d,_ in calls(days,bars,plan["strategy"]) if d>="2007"]
            first = (BLOCKS+1)*plan["strategy"]["rebalance_sessions"]-1
            print("same breaches as passive",all((r["split"][2]<=.75)==(r["passive"][2]<=.75) for r in rows))
            for key in rows[0]:
                returns,dd,floors = zip(*(r[key] for r in rows))
                starts = [grid[first+i] for i,f in enumerate(floors) if f<=.75]
                print(key,len(starts),starts[:1],starts[-1:],*[round(x,3) for x in
                      (min(returns),median(dd),min(dd),median(r[key][0]-r["SPY"][0] for r in rows))])
            print("split improves worst close",sum(r["selector"][2]<r["split"][2]-1e-10 for r in rows),
                  "worsens",sum(r["selector"][2]>r["split"][2]+1e-10 for r in rows))
