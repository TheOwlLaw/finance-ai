"""Rolling paper-length returns for the plurality selector against passive funds."""
from math import isclose
from analysis.selector_votes import BLOCKS,calls,early,panel,read,simulate,votes,plurality
from analysis.trial_horizon import summarize


def orders(grid,picks,daily,start,length,step):
    if start < BLOCKS*step+step-1 or start+length>len(grid) or length<=0 or step<=0:
        raise ValueError("Incomplete selector history or outcome")
    result = {}
    for i in range(start,start+length,step):
        rule = plurality([daily[j] for j in range(i-step+1,i+1)])
        day = grid[i]
        result[day] = (picks[day][0] if rule=="Momentum" else rule,False)
    return result


def close_floor(days,bars,schedule,fee,expected):
    # Mark before hypothetical exit costs. Keep the original path after a breach.
    cost = fee/10000
    units = floor = 1.0
    held = None
    for day in days:
        if day in schedule:
            target = schedule[day][0]
            if target!=held:
                if held:
                    units *= bars[held][day]["o"]*(1-cost)
                if target:
                    units /= bars[target][day]["o"]*(1+cost)
                held = target
        value = units*bars[held][day]["c"] if held else units
        floor = min(value,floor)
    if not isclose(value*(1-cost if held else 1),1+expected,rel_tol=1e-10):
        raise ValueError("Terminal wealth mismatch")
    return floor


def outcomes(days,bars,plan,fee):
    strategy = plan["strategy"]
    length,step = plan["evaluation_sessions"],strategy["rebalance_sessions"]
    picks = dict(calls(days,bars,strategy))
    grid = [d for d in picks if d>="2007"]
    daily = dict(votes(grid,bars,picks,step,fee))
    for start in range(BLOCKS*step+step-1,len(grid)-length+1):
        window = grid[start:start+length]
        schedule = orders(grid,picks,daily,start,length,step)
        books = simulate(window,bars,schedule,fee)
        qqq = simulate(window,bars,{window[0]:("QQQ",False)},fee)["base"]
        net = books["base"]["net"]
        floor = close_floor(window,bars,schedule,fee,net)
        yield dict(floor=floor,start=window[0],end=window[-1],net=100*net,
                   drawdown=100*books["base"]["drawdown"],SPY=100*(net-books["spy"]["net"]),
                   QQQ=100*(net-qqq["net"]))


def stats(rows,key,length):
    gaps = [r[key] for r in rows]
    summary = summarize(gaps,length)
    summary["ties"] = round(100*sum(abs(g)<=1e-9 for g in gaps)/len(gaps),1)
    summary["losses"] = round(100*sum(g< -1e-9 for g in gaps)/len(gaps),1)
    return summary


if __name__=="__main__":
    plan = read("config/paper_trial_v1.json")
    for source in (early,panel):
        days,bars = source(plan["strategy"]["symbols"])
        for fee in (10,30):
            rows = list(outcomes(days,bars,plan,fee))
            print(rows[0]["start"],rows[-1]["end"],fee,min(rows,key=lambda r:r["net"]))
            limit = 1-plan["strategy_loss_stop_dollars"]/plan["initial_cash_each_leg"]
            print("breaches",sum(r["floor"]<=limit for r in rows),"minimum",min(r["floor"] for r in rows))
            for key in ("SPY","QQQ"):
                print(key,stats(rows,key,plan["evaluation_sessions"]))
            print("worst drawdown",min(r["drawdown"] for r in rows),"both wins",
                  round(100*sum(min(r["SPY"],r["QQQ"])>1e-9 for r in rows)/len(rows),1))
