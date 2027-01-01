"""Read-only reconstruction of the prospective afternoon comparison."""
from datetime import timedelta
from math import isfinite
from statistics import fmean

from .afternoon_breadth import FUNDS, LIMITS, ROOT, at, digest, load, validate
from .timeutils import parse_timestamp


def check_quotes(quotes, when):
    stamps = []
    for symbol in FUNDS:
        item = quotes[symbol]
        bid, ask = item['bid'], item['ask']
        stamp = parse_timestamp(item['time'])
        if (not stamp or not 0 < (when-stamp).total_seconds() <= LIMITS['max_age_seconds']
                or not all(isfinite(p) and p>0 for p in (bid,ask)) or ask<bid
                or 20000*(ask-bid)/(ask+bid)>LIMITS['max_spread_bps']):
            raise ValueError('Invalid boundary quote')
        stamps.append(stamp)
    if (max(stamps)-min(stamps)).total_seconds()>LIMITS['max_skew_seconds']:
        raise ValueError('Unaligned quotes')


def describe(day, call, result, now):
    validate(call,day)
    prediction = call['prediction']
    target = prediction['target']
    ready = at(day,'15:50')+timedelta(minutes=16)
    observed = parse_timestamp(call['observed'])
    if observed > now:
        raise ValueError('Future registration')
    row = {'Session':day,'Recorded (ET)':observed.astimezone(ready.tzinfo).strftime('%H:%M:%S'),
           'Sectors ahead':prediction['leaders'],'Pick':target,
           'Status':'Pending' if now<ready else 'Awaiting collector'}
    if result is None:
        return row
    if now<ready or result['registration']!=digest(call):
        raise ValueError('Premature or mismatched result')
    if result['status']=='unavailable':
        row['Status'] = 'Unavailable - '+result['reason']
        return row
    first,last = result['first'],result['last']
    check_quotes(first,at(day,'13:00'))
    check_quotes(last,at(day,'15:50'))
    returns = {s:last[s]['bid']/first[s]['ask']-1 for s in FUNDS}
    if (result['status']!='measured' or result['returns']!=returns
            or result['gap']!=returns[target]-returns['SPY']):
        raise ValueError('Inconsistent result')
    row['Status'] = 'Measured'
    row.update({s:100*v for s,v in returns.items()})
    row['Model'] = row[target]
    return row


def scorecard(root,now):
    rows = []
    for path in sorted((root/ROOT).glob('????-??-??.json'),reverse=True):
        out = path.with_suffix('.score.json')
        rows.append(describe(path.stem,load(path),load(out) if out.exists() else None,now))
    measured = [r for r in rows if r['Status']=='Measured']
    comparisons = []
    if measured:
        for symbol in FUNDS:
            gaps = [r['Model']-r[symbol] for r in measured]
            comparisons.append({'Against':symbol,'Wins':sum(v>0 for v in gaps),
                                'Ties':gaps.count(0),'Losses':sum(v<0 for v in gaps),
                                'Mean gap (pp)':round(fmean(gaps),4)})
    return rows,comparisons


def missing_sessions(calendar, rows, now):
    """Audit full trading windows from the first verified registration onward."""
    if not rows:
        return []
    dates = [s["date"] for s in calendar]
    registered = {r["Session"] for r in rows}
    if dates != sorted(set(dates)) or not registered.issubset(dates):
        raise ValueError("Calendar does not cover registrations")
    start = min(registered)
    return [s["date"] for s in calendar if s["date"]>=start and s["date"] not in registered
            and s["open"]=="09:30" and at(s["date"],s["close"])>=at(s["date"],"16:00")
            and now>=at(s["date"],"12:45")]
