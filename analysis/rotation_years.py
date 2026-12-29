"""Calendar-year contributions to compounded strategy wealth relative to SPY."""
from math import log, expm1
from statistics import median
from analysis.leader_lag import calls, early, read, simulate
from analysis.dbc_ridge import panel


def contributions(days, bars, schedule, cost):
    # Prefix valuations avoid resetting holdings and momentum at year boundaries.
    previous = 0
    result = {}
    for i,day in enumerate(days):
        if i+1<len(days) and days[i+1][:4]==day[:4]:
            continue
        orders = {d:v for d,v in schedule.items() if d<=day}
        books = simulate(days[:i+1],bars,orders,cost)
        ratio = (1+books["base"]["net"])/(1+books["spy"]["net"])
        # simulate liquidates at each prefix end. Fees cancel if both legs
        # hold funds. If the strategy holds cash, undo SPY's early sale.
        if i+1<len(days) and not orders[max(orders)][0]:
            ratio *= 1-cost/10000
        current = log(ratio)
        result[day[:4]] = current-previous
        previous = current
    return result


def run():
    plan = read("config/paper_trial_v1.json")
    strategy = plan["strategy"]
    step = strategy["rebalance_sessions"]
    for source in (early,panel):
        days,bars = source(strategy["symbols"])
        picks = dict(calls(days,bars,strategy))
        grid = [d for d in picks if d >= "2007"]
        rows = []
        for offset in range(step):
            sample = grid[offset:]
            orders = {d:picks[d] for d in sample[::step]}
            rows.append(contributions(sample,bars,orders,plan["cost_bps_each_fill"]))
        years = sorted(set.intersection(*(set(row) for row in rows)))
        best = max(years,key=lambda y:median(row[y] for row in rows))
        print(grid[0],grid[-1],best)
        for omit in (None,best,"individual"):
            values = [100*expm1(sum(row.values())-(max(row.values()) if omit=="individual"
                      else row.get(omit,0))) for row in rows]
            print(omit,sum(x>0 for x in values),[round(x,2) for x in (min(values),median(values),max(values))])


if __name__=="__main__":
    run()
