"""Compare rolling momentum allocations using only prior closes for each open."""
import json
from pathlib import Path
from statistics import median, pstdev

from .strategy_experiment import choose_target, digest, normalize_bars, simulate


def leaders(days, bars, strategy):
    width = strategy['lookback'] + 1
    return {i: choose_target({s: [bars[s][d]['c'] for d in days[i-width:i]]
                              for s in strategy['symbols']}, strategy)
            for i in range(width, len(days))}


def book(days, bars, targets, start, stop, interval, cost, stagger=True):
    """Target i uses the close before open i. Positions drift between resets."""
    fee = cost / 10000
    n = interval if stagger else 1
    positions = [(None, 1/n)] * n
    peak, loss = 1., 0.
    for i in range(start, stop):
        k = i-start
        day = days[i]
        updates = range(n) if not k else ([(k-1) % n] if stagger or k % interval == 0 else [])
        for slot in updates:
            target = targets[i-n+1+slot if not k else i]
            old, units = positions[slot]
            if old == target:
                continue
            cash = units if old is None else units * bars[old][day]['o'] * (1-fee)
            positions[slot] = (target, cash if target is None else cash / (bars[target][day]['o'] * (1+fee)))
        value = sum(q if s is None else q * bars[s][day]['c'] for s,q in positions)
        peak = max(peak,value)
        loss = min(loss,value/peak-1)
    return value-1, loss


def evaluate(days, bars, targets, start, stop, interval, cost):
    stagger = book(days,bars,targets,start,stop,interval,cost)
    original = book(days,bars,targets,start,stop,interval,cost,False)
    spy = book(days,bars,{start:'SPY'},start,stop,stop-start,0,False)
    return dict(stagger=stagger, original=original, spy=spy,
                passes=stagger[0]>max(original[0],spy[0]) and stagger[1]>=max(original[1],spy[1]))


def main():
    def read(path):
        return json.loads(Path(path).read_text(encoding='utf8'))
    audit = read('config/staggered_momentum_v1.json')
    plan = read('config/strategy_experiment_v1.json')
    strategy = read('config/paper_trial_v1.json')['strategy']
    panel = read('research_runs/etf-regime-research-v1-sip/dataset.json')
    if (digest(plan) != audit['base_hash'] or panel['plan_hash'] != digest(plan)
            or strategy not in plan['strategies'] or digest(panel['bars']) != panel['dataset_hash']
            or (panel['feed'],panel['adjustment']) != ('sip','all')):
        raise ValueError('Unexpected plan or data')
    days,bars = normalize_bars(panel['bars'],plan['symbols'],'SPY')
    targets = leaders(days,bars,strategy)
    interval = strategy['rebalance_sessions']
    results = []
    for cost in audit['costs']:
        for period, bounds in plan['periods'].items():
            indices = [i for i,d in enumerate(days) if bounds[0]<=d<=bounds[1]]
            start,stop = indices[0],indices[-1]+1
            row = evaluate(days,bars,targets,start,stop,interval,cost)
            reference = simulate(days,bars,strategy,*bounds,'SPY',100,cost)['performance']
            if any(abs(reference[key]-v)>1e-9 for key,v in zip(('total_return','max_drawdown'),row['original'])):
                raise ValueError('Original strategy mismatch')
            rolling = {days[i]:evaluate(days,bars,targets,i,i+63,interval,cost)
                       for i in range(start,stop-62)}
            results.append(dict(cost=cost,period=period,full=row,rolling=rolling))
            print(cost,period,*[tuple(round(100*v,2) for v in row[k]) for k in ('stagger','original','spy')])
            for k in ('stagger','original'):
                excess = [r[k][0]-r['spy'][0] for r in rolling.values()]
                print(k,len(excess),sum(v>0 for v in excess),round(median(excess)*100,2),round(pstdev(excess)*100,2))
    report = dict(audit=audit,dataset=panel['dataset_hash'],results=results,
                  passed=all(r['full']['passes'] for r in results))
    output = Path('research_runs') / f'staggered-{digest(report)[:16]}.json'
    if not output.exists():
        with output.open('x') as stream:
            json.dump(report,stream,allow_nan=False)
    print(output,report['passed'])


if __name__ == '__main__':
    main()
