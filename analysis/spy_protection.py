"""SPY trend protection with a fixed month of confirmation and next-open trading."""
from statistics import mean
from analysis.dbc_ridge import panel
from analysis.leader_lag import early,read,simulate


def decisions(days,bars):
    if days!=sorted(set(days)) or len(days)<220:
        raise ValueError("Need 220 ordered closes")
    prices = [bars["SPY"][d]["c"] for d in days]
    streak = 0
    for i in range(199,len(days)):
        streak = streak+1 if prices[i]<mean(prices[i-199:i+1]) else 0
        if i<219:
            continue
        pick = "SPY"
        if streak>=21:
            def growth(s):
                return bars[s][days[i]]["c"]/bars[s][days[i-126]]["c"]
            pick = max(("IEF","GLD"),key=growth)
            if growth(pick)<=1:
                pick = None
        yield days[i+1] if i+1<len(days) else None,pick,streak


def missed_moves(schedule,bars):
    start = None
    for day,(pick,_) in schedule.items():
        if start is None and pick!="SPY":
            start = day
        elif start is not None and pick=="SPY":
            yield start,day,100*(bars["SPY"][day]["o"]/bars["SPY"][start]["o"]-1)
            start = None
    if start is not None:
        yield start,None,100*(bars["SPY"][day]["c"]/bars["SPY"][start]["o"]-1)


def evaluate(days,bars):
    rows = list(decisions(days,bars))
    print(rows[0][0],days[-1],"next",rows[-1][1:])
    schedule = {day:(pick,False) for day,pick,_ in rows[:-1]}
    cash = {day:("SPY" if pick=="SPY" else None,False) for day,(pick,_) in schedule.items()}
    print("defensive days",sum(s!="SPY" for s,_ in schedule.values()))
    print([(a,b,round(v,2)) for a,b,v in missed_moves(schedule,bars)])
    for cost in (10,30):
        for name,plan in (("fund",schedule),("cash",cash)):
            run = simulate(list(plan),bars,plan,cost)
            base,spy = run["base"],run["spy"]
            print(cost,name,base["trades"],*[round(100*v,2) for v in
                  (base["net"],spy["net"],base["net"]-spy["net"],base["drawdown"],spy["drawdown"])])


if __name__=="__main__":
    names = read("config/paper_trial_v1.json")["strategy"]["symbols"]
    for data in (early(names),panel(names)):
        evaluate(*data)
