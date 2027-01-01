"""Audit selection and spread costs on paired afternoon quotes."""
from statistics import fmean, median

from .afternoon_history import ROOT, FUNDS, at, load, predict
from .afternoon_report import check_quotes


def components(row):
    day = row['day']
    call = predict(row['first'],row['last'])
    if any(row[k]!=v for k,v in call.items()):
        raise ValueError('Prediction mismatch')
    first,last = row['entry'],row['exit']
    check_quotes(first,at(day,'13:00'))
    check_quotes(last,at(day,'15:50'))
    def mid(item):
        return (item['bid']+item['ask'])/2
    gross = {s:mid(last[s])/mid(first[s])-1 for s in FUNDS}
    net = {s:last[s]['bid']/first[s]['ask']-1 for s in FUNDS}
    if net!=row['returns']:
        raise ValueError('Quotes do not reproduce stored returns')
    pick = call['target']
    return dict(day=day,pick=pick,mid=10000*(gross[pick]-gross['SPY']),
                net=10000*(net[pick]-net['SPY']),
                stock_cost=10000*(gross[pick]-net[pick]),
                spy_cost=10000*(gross['SPY']-net['SPY']))


def audit(rows):
    dates = [r['day'] for r in rows]
    if dates!=sorted(set(dates)) or any(d>='2026-12-17' for d in dates):
        raise ValueError('Expected unique historical dates')
    samples = [components(r) for r in rows if r['status']=='measured']
    if len(samples)<2:
        raise ValueError('Too few complete observations')
    result = {}
    for key in ('mid','net'):
        values = [s[key] for s in samples]
        omitted = {s['day']:fmean(values[:i]+values[i+1:]) for i,s in enumerate(samples)}
        ranked = sorted(values)
        flip = next((i for i in range(len(values)) if fmean(ranked[i:])>=0),None)
        result[key] = dict(mean=fmean(values),median=median(values),omit_worst_to_break_even=flip,
                           low=min(omitted.values()),high=max(omitted.values()),
                           worst_day=max(omitted,key=omitted.get))
    for key in ('stock_cost','spy_cost'):
        result[key] = fmean(s[key] for s in samples)
    return result,samples


if __name__=='__main__':
    rows = [load(p) for p in sorted(ROOT.glob('????-??-??.json'))]
    report,samples = audit(rows)
    print(len(rows),len(samples),report)
    for s in ('QQQ','RSP'):
        selected = [r for r in samples if r['pick']==s]
        if selected:
            print(s,len(selected),fmean(r['net'] for r in selected))
