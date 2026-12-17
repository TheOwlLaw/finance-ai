"""Three-slot momentum with next-open execution, isolated from orders."""
from math import isclose, log
from pathlib import Path
from statistics import median
from .rotation_replay import panel, read, liquidated
from .strategy_experiment import simulate


def allocate(cash, holdings, picks, slots, rate):
    """Opening dollar values. Solve for wealth after costs on net trades."""
    if not 0 <= rate < 1 or slots < 1 or len(set(picks)) != len(picks) or len(picks)>slots:
        raise ValueError('Invalid basket')
    gross = cash+sum(holdings.values())
    lo,hi = 0.,gross
    for _ in range(55):
        net = (lo+hi)/2
        target = {s:net/slots for s in picks}
        traded = sum(abs(target.get(s,0)-holdings.get(s,0)) for s in holdings.keys() | target.keys())
        if net+rate*traded>gross:
            hi = net
        else:
            lo = net
    return net*(slots-len(picks))/slots,target


def basket(days, bars, plan, start, end, bps, slots):
    first = days.index(start)
    n = plan['lookback']
    if first <= n or start>end:
        raise ValueError('Insufficient history')
    cash, shares = 1.,{}
    peak, worst = 1.,0.
    active, best = {},0.
    last = max(i for i,d in enumerate(days) if d<=end)
    for i in range(first,last+1):
        day = days[i]
        if (i-first)%plan['rebalance_sessions']==0:
            scores = {s:bars[s][days[i-1]]['c']/bars[s][days[i-1-n]]['c']
                      for s in plan['symbols']}
            picks = [s for s in sorted(scores,key=lambda s:(-scores[s],s)) if scores[s]>1][:slots]
            # Attribute one uninterrupted holding at a time. Keep all other
            # weights and the realized proportional cost drag fixed.
            stop = i+plan['rebalance_sessions']
            until, field = (days[stop],'o') if stop<=last else (days[last],'c')
            def growth(s):
                return bars[s][until][field]/bars[s][day]['o']
            gross = (slots-len(picks)+sum(growth(s) for s in picks))/slots
            best = max([best]+[v for s,v in active.items() if s not in picks])
            active = {s:active.get(s,0)+log(gross/(gross+(growth('SPY')-growth(s))/slots))
                      for s in picks}
            current = {s:q*bars[s][day]['o'] for s,q in shares.items()}
            cash, target = allocate(cash,current,picks,slots,bps/10000)
            shares = {s:v/bars[s][day]['o'] for s,v in target.items()}
        final = i+1==len(days) or days[i+1]>end
        value = cash+sum(q*bars[s][day]['c'] for s,q in shares.items())*(1-bps/10000 if final else 1)
        peak = max(peak,value)
        worst = min(worst,value/peak-1)
    return dict(net=value-1,drawdown=worst,best=max([best]+list(active.values())))


def main():
    strategy = read('config/paper_trial_v1.json')['strategy']
    directory = Path('research_runs')/read('config/breadth_credit_v1.json')['id']
    days,bars,_ = panel(directory,strategy['symbols'])
    for start,end in [('2017-01-01',days[-1]),('2017-01-01','2022-12-31'),('2023-01-01',days[-1])]:
        for cost in (10,30):
            rows = []
            for day in [d for d in days if d>=start][:21]:
                ref = simulate(days,bars,strategy,day,end,'SPY',1,cost)
                single = liquidated(ref['equity_curve'],ref['final_holding'] is not None,cost)
                spy = liquidated(ref['benchmark_curve'],True,cost)
                check = basket(days,bars,strategy,day,end,cost,1)
                if any(not isclose(check[k],single[k],abs_tol=1e-10) for k in single):
                    raise ValueError('Single holding mismatch')
                single.update(best=check["best"])
                rows.append((basket(days,bars,strategy,day,end,cost,3),single,spy))
            print(start,end,cost,[[round(100*median(r[i][k] for r in rows),2)
                                    for k in ('net','drawdown')] for i in range(3)],
                  [sum(r[0]['net']>r[i]['net'] for r in rows) for i in (1,2)],
                  [round(100*median(r[i]['best'] for r in rows),2) for i in (0,1)])


if __name__ == '__main__':
    main()
