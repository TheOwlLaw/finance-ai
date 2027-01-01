"""Test a single-day sensitivity filter across staggered starting dates."""
from statistics import median
from .breadth_credit import load_panel
from .momentum_context import sensitivity
from .strategy_experiment import choose_target


def decisions(days, prices, strategy, offset, *, screen=sensitivity):
    for i in range(126+offset,len(days)-1,21):
        history = {s:[prices[s][d]['c'] for d in days[i-126:i+1]] for s in strategy['symbols']}
        pick = choose_target(history,strategy)
        switch = pick not in (None,'SPY') and bool(screen(history,strategy))
        yield days[i+1],pick,switch


def replay(days, prices, strategy, offset, bps, *, screen=sensitivity):
    books = {k:[1.,None] for k in ('original','filtered','spy')}
    rate = bps/10000
    fragile = total = 0
    for entry,pick,switch in decisions(days, prices, strategy, offset, screen=screen):
        fragile += switch
        total += 1
        for name,target in [('original',pick),('filtered','SPY' if switch else pick),('spy','SPY')]:
            units,held = books[name]
            if held == target:
                continue
            if held:
                units *= prices[held][entry]['o']*(1-rate)
            if target:
                units /= prices[target][entry]['o']*(1+rate)
            books[name] = [units,target]
    returns = {k:(units*prices[s][days[-1]]['c']*(1-rate) if s else units)-1
               for k,(units,s) in books.items()}
    return dict(returns,fragile=fragile,total=total)


def main():
    _,_,_,strategy,days,prices,_ = load_panel()
    for bps in (10,30):
        runs = [replay(days,prices,strategy,i,bps) for i in range(21)]
        print(days[127],days[-1],bps,'median switches',median(r['fragile'] for r in runs))
        for name in ('original','filtered','spy'):
            print(name,round(100*median(r[name] for r in runs),2))
        for name in ('original','spy'):
            gaps = [r['filtered']-r[name] for r in runs]
            print('vs',name,sum(g>0 for g in gaps),round(100*median(gaps),2))


if __name__ == '__main__':
    main()
