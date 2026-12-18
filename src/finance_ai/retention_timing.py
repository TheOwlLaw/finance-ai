"""Paired timing counterfactuals for the retained leadership experiment."""
import json
from pathlib import Path
from statistics import median

from .leader_retention import signals, carried
from .leadership_ramp import ramp
from .rotation_replay import panel, read
from .strategy_experiment import digest


def accelerated(days, bars, eligible):
    result = {}
    for i,day in enumerate(days):
        if day not in eligible:
            continue
        def gross(s):
            return bars[s][days[i-1]]['c']/bars[s][days[i-64]]['c']
        result[day] = [s for s in eligible[day] if s!='QQQ' or gross(s)>=gross('SPY')]
    return result


def delayed(days, bars, picks, count, delay, bps):
    # Split a DBC entry into an interim SPY position and a scheduled DBC buy.
    if not 0 < delay < count or len(days)<count:
        raise ValueError('Invalid schedule')
    slots = [(None,1/count)]*count
    fee = bps/10000
    pending = {}
    peak, loss, fills = 1., 0., 0
    for i,day in enumerate(days):
        slot = i%count
        target = picks[day]
        if target=='DBC' and slots[slot][0]!='DBC':
            pending[i+delay] = slot
            target = 'SPY'
        updates = [(slot,target)]
        if i in pending:
            updates.append((pending.pop(i),'DBC'))
        for k,symbol in updates:
            old,units = slots[k]
            if old==symbol:
                continue
            if old is not None:
                units *= bars[old][day]['o']*(1-fee)
                fills += 1
            slots[k] = symbol,units/(bars[symbol][day]['o']*(1+fee))
            fills += 1
        equity = sum(q if s is None else q*bars[s][day]['c'] for s,q in slots)
        if i==len(days)-1:
            equity *= 1-fee
        peak = max(peak,equity)
        loss = min(loss,equity/peak-1)
    return dict(net=100*(equity-1),drawdown=100*loss,trades=fills+count)


def main():
    directory = Path('research_runs/dollar-filter-v1')
    strategy = read('config/paper_trial_v1.json')['strategy']
    days,bars,inputs = panel(directory,strategy['symbols'])
    entries,eligible = signals(days,bars,strategy)
    early = accelerated(days,bars,eligible)
    report = dict(inputs=inputs,delay=5,confirm=63,count=21,bps=10,periods={})
    for start,end in [('2017','2023-12-31'),('2024',days[-1]),('2017',days[-1])]:
        period = [d for d in days if start<=d<=end]
        rows = []
        for i in range(21):
            window = period[i:]
            base = carried(window,entries,eligible,21)
            fast = carried(window,entries,early,21)
            rows.append(dict(start=window[0],base=ramp(window,bars,base,21,10),
                             spy=ramp(window,bars,dict.fromkeys(window,'SPY'),21,10),
                             dbc=delayed(window,bars,base,21,5,10),
                             qqq=ramp(window,bars,fast,21,10),
                             both=delayed(window,bars,fast,21,5,10)))
        report['periods'][start+'/'+end] = rows
        for name in ('dbc','qqq','both'):
            gaps = [r[name]['net']-r['base']['net'] for r in rows]
            print(start,end,name,round(median(gaps),2),sum(g>0 for g in gaps),
                  sum(r[name]['net']>r['spy']['net'] for r in rows),
                  [round(median(r[name][k] for r in rows),2) for k in ('net','drawdown','trades')],flush=True)
    path = directory/('timing-retention-'+digest(report)[:16]+'.json')
    if not path.exists():
        with path.open('x') as stream:
            json.dump(report,stream,allow_nan=False)
    print(path)


if __name__=='__main__':
    main()
