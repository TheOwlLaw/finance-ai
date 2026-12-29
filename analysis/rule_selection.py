"""Select among three rules using only completed 21-session blocks."""
from statistics import median
from analysis.rotation_years import calls, early, panel, read, simulate

RULES = ("SPY","QQQ","Momentum")
BLOCKS = 12


def schedules(days,picks,step):
    return {name:{d:(picks[d][0] if name=="Momentum" else name,False)
                  for d in days[::step]} for name in RULES}


def select(past,bars,picks,step,fee,allowed=RULES):
    if step<=0 or len(past)!=BLOCKS*step or sorted(set(past))!=past:
        raise ValueError("Need one complete year of blocks")
    scores = {name:simulate(past,bars,orders,fee)["base"]["net"]
              for name,orders in schedules(past,picks,step).items()}
    return max(allowed,key=scores.get)


def replay(days,bars,picks,step,fee):
    days = days[:len(days)//step*step]
    start = BLOCKS*step
    sample = days[start:]
    controls = schedules(sample,picks,step)
    chosen = {}
    passive_pair = {}
    for i in range(start,len(days),step):
        rule = select(days[i-start:i],bars,picks,step,fee)
        chosen[days[i]] = controls[rule][days[i]]
        pair = select(days[i-start:i],bars,picks,step,fee,("SPY","QQQ"))
        passive_pair[days[i]] = controls[pair][days[i]]
    controls["Pair"] = passive_pair
    def book(schedule):
        return simulate(sample,bars,schedule,fee)["base"]
    result = book(chosen)
    return {name:100*((1+result["net"])/(1+book(orders)["net"])-1)
            for name,orders in controls.items()}


def run():
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    step = strategy["rebalance_sessions"]
    for source in (early,panel):
        days,bars = source(strategy["symbols"])
        picks = dict(calls(days,bars,strategy))
        grid = [d for d in picks if d>="2007"]
        for cost in (10,30):
            rows = [replay(grid[i:],bars,picks,step,cost) for i in range(step)]
            print(grid[BLOCKS*step],grid[-1],cost,select(grid[-BLOCKS*step:],bars,picks,step,cost))
            for name in rows[0]:
                values = [r[name] for r in rows]
                print(name,round(median(values),2),sum(x>1e-8 for x in values))
            print("both passive",sum(min(r["SPY"],r["QQQ"])>1e-8 for r in rows))


if __name__=="__main__":
    run()
