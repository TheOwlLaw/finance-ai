"""Separate gross cash accrual estimate for the fixed opening quote study."""
from datetime import date, timedelta
from math import isfinite
from pathlib import Path
from uuid import uuid4

from .afternoon_breadth import load, store
from .open_comparison import ROOT, PLAN, PIN, calendar, history, score
from .timeutils import parse_timestamp, utc_now


def estimate(entry, mark, through, actions):
    start = date.fromisoformat(PLAN['first'])
    end = date.fromisoformat(through)
    if end <= start:
        raise ValueError('Missing holding period')
    rates = dict.fromkeys(PLAN['symbols'], 0.)
    seen = set()
    for kind, action in actions:
        symbol = action['symbol']
        key = action['id']
        if not key or key in seen or symbol not in rates:
            raise ValueError('Ambiguous corporate action')
        seen.add(key)
        if kind != 'cash_dividends':
            raise ValueError('Noncash action requires review')
        if not start < date.fromisoformat(action['ex_date']) <= end:
            continue
        rate = float(action['rate'])
        if not isfinite(rate) or rate <= 0 or action.get('special') is not False:
            raise ValueError('Unsupported distribution')
        rates[symbol] += rate
    price = score(entry, mark)
    accrual = {s:rates[s]/(entry[s]['ask']*(1+PLAN['bps']/10000)) for s in rates}
    accrual['50/50'] = sum(accrual[s] for s in PLAN['mix'])/2
    return [{'Fund':s, 'Price %':round(100*price[s],4),
             'Gross distributions (pp)':round(100*accrual[s],4),
             'Estimated return %':round(100*(price[s]+accrual[s]),4)}
            for s in price]


def refresh(root, market):
    days = calendar(root)
    path = root/ROOT/'actions.json'
    now = utc_now()
    if path.exists():
        last = load(path)
        elapsed = now-parse_timestamp(last['checked'])
        if last['registration']!=PIN or elapsed.total_seconds()<0:
            raise ValueError('Invalid distribution snapshot')
        if elapsed<timedelta(hours=6) and len(history(root))==last['marks']:
            return
    first = date.fromisoformat(days[0]['date'])
    end = date.fromisoformat(days[-1]['date'])
    actions = list(market.corporate_actions(PLAN['symbols'],
                   (first-timedelta(days=90)).isoformat(),(end+timedelta(days=90)).isoformat()))
    temp = path.with_suffix('.'+uuid4().hex+'.tmp')
    store(temp,dict(registration=PIN, checked=now.isoformat(), actions=actions, marks=len(history(root))))
    temp.replace(path)


def display(root, rows):
    cached = load(root/ROOT/'actions.json')
    checked = parse_timestamp(cached['checked'])
    if cached['registration']!=PIN or checked>utc_now() or cached['marks']!=len(rows):
        raise ValueError('Stale distribution snapshot')
    if not rows or rows[-1]['Status'] not in ('Interim','Final'):
        return cached['checked'], []
    through = rows[-1]['Date']
    entry = load(root/ROOT/(PLAN['first']+'.json'))
    mark = load(root/ROOT/(through+'.json'))
    if checked < parse_timestamp(mark['checked']):
        raise ValueError('Distribution check precedes quote')
    return cached['checked'], estimate(entry['quotes'],mark['quotes'],through,cached['actions'])


if __name__=='__main__':
    from .form4_forward import clients
    refresh(Path('.'), clients()[1])
    print(display(Path('.'),history(Path('.'))))
