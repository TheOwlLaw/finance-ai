"""Exposure-preserving retrospective timing comparisons. No trade signals."""
import json
import math
from pathlib import Path
from statistics import median

from .rotation_replay import panel, read, liquidated
from .strategy_experiment import digest, simulate


def shifted_net(targets, opens, final, bps):
    if len(targets)!=len(opens) or not targets or not 0 <= bps < 10000:
        raise ValueError('Invalid schedule')
    rate = bps/10000
    units = 1.
    held = None
    for target, prices in zip(targets, opens):
        if target == held:
            continue
        if held:
            units *= prices[held]*(1-rate)
        if target:
            units /= prices[target]*(1+rate)
        held = target
    if held:
        units *= final[held]*(1-rate)
    return units-1


def fills(targets):
    held = None
    count = 0
    for target in targets:
        if held != target:
            count += int(held is not None)+int(target is not None)
            held = target
    return count+int(held is not None)


def audit(days, bars, strategy, first, end, bps):
    window = [d for d in days if first <= d <= end]
    block = strategy['rebalance_sessions']
    window = window[:len(window)//block*block]
    if len(window)<2*block:
        raise ValueError('Need at least two full blocks')
    run = simulate(days,bars,strategy,first,window[-1],'SPY',100,bps)
    decisions = run['decisions']
    if [r['fill_session'] for r in decisions]!=window[::block]:
        raise ValueError('Unexpected rebalance dates')
    targets = [r['target'] for r in decisions]
    opens = [{s:bars[s][d]['o'] for s in strategy['symbols']} for d in window[::block]]
    final = {s:bars[s][window[-1]]['c'] for s in strategy['symbols']}
    actual = liquidated(run['equity_curve'],bool(targets[-1]),bps)['net']
    if not math.isclose(actual,shifted_net(targets,opens,final,bps),abs_tol=1e-10):
        raise ValueError('Unshifted replay failed to reproduce strategy')
    controls = [shifted_net(targets[i:]+targets[:i],opens,final,bps) for i in range(1,len(targets))]
    count = fills(targets)
    if count != len(run['fills'])+int(targets[-1] is not None):
        raise ValueError('Trade count mismatch')
    matched = [v for i,v in enumerate(controls,1) if fills(targets[i:]+targets[:i])==count]
    return dict(fills=count,matched_count=len(matched),matched_gap=actual-median(matched) if matched else None,
                start=window[0],end=window[-1],blocks=len(targets),decisions=digest(decisions),
                actual=actual,spy=liquidated(run['benchmark_curve'],True,bps)['net'],
                controls=controls, gap=actual-median(controls),
                fraction_beaten=sum(actual>x+1e-10 for x in controls)/len(controls))


def main():
    root = Path('research_runs')/read('config/breadth_credit_v1.json')['id']
    trial = read('config/paper_trial_v1.json')
    strategy = trial['strategy']
    days, bars, inputs = panel(root,strategy['symbols'])
    bps = trial['cost_bps_each_fill']
    report = dict(strategy=strategy,bps=bps,inputs=inputs,periods={})
    for start,end in [('2017-01-01',days[-1]),('2017-01-01','2023-12-31'),('2024-01-01',days[-1])]:
        starts = [d for d in days if start<=d<=end][:21]
        if len(starts)!=21:
            raise ValueError('Missing start dates')
        rows = [audit(days,bars,strategy,d,end,bps) for d in starts]
        report['periods'][start+'/'+end] = rows
        matched = [r['matched_gap'] for r in rows if r['matched_gap'] is not None]
        print('same fills', len(matched),sum(g>1e-10 for g in matched),
              round(100*median(matched),2) if matched else None)
        print(start,end,'beats median',sum(r['gap']>1e-10 for r in rows),
              'beats SPY',sum(r['actual']>r['spy']+1e-10 for r in rows),
              {k:round(100*median(r[k] for r in rows),2) for k in ('actual','spy','gap','fraction_beaten')})
    path = root/('timing-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False,indent=2)
    print(path)


if __name__=='__main__':
    main()
