"""Fixed quote comparison of December 17 signals. No orders or account reads."""
from datetime import timedelta
from pathlib import Path
from time import sleep
import sys

from .afternoon_breadth import load, store
from .form4_forward import clients
from .inventory_quotes import boundary, MissingQuote
from .leadership_forward import stamp
from .strategy_experiment import digest
from .timeutils import parse_timestamp, utc_now

ROOT = Path('research_runs/open-comparison-v1')
PLAN = dict(first='2026-12-18', sessions=21, minute=5, bps=10, feed='sip',
            symbols=['SPY','QQQ','IEF','DBC'], mix=['SPY','QQQ'],
            quotes=dict(max_age_seconds=15,max_spread_bps=15,max_skew_seconds=10),
            measure='First ask to subsequent bids, price only. Missing quotes invalidate that mark.',
            orders=False)
PIN = 'bfc819635832420be29f7a088f365d709b73f6b0f3da6eb83ce650bf6263d8d8'


def point(day):
    return stamp(day,'open')+timedelta(minutes=PLAN['minute'])


def register():
    broker,_ = clients()
    calendar = broker.calendar(PLAN['first'],'2027-02-01')[:22]
    now = utc_now()
    if (len(calendar)!=22 or calendar[0]['date']!=PLAN['first'] or
            now>=stamp(calendar[0],'open') or
            abs((parse_timestamp(broker.clock()['timestamp'])-now).total_seconds())>30):
        raise ValueError('Registration window or clock mismatch')
    data = dict(plan=PLAN,calendar=calendar,observed=now.isoformat())
    ROOT.mkdir(parents=True,exist_ok=True)
    store(ROOT/'registration.json',data)
    print(digest(data),calendar[-1]['date'])


def score(entry, mark):
    rate = PLAN['bps']/10000
    returns = {s:mark[s]['bid']*(1-rate)/(entry[s]['ask']*(1+rate))-1
               for s in PLAN['symbols']}
    returns['50/50'] = sum(returns[s] for s in PLAN['mix'])/2
    return returns


def calendar(root):
    data = load(root/ROOT/'registration.json')
    days = data['calendar']
    if (digest(data)!=PIN or data['plan']!=PLAN or
            parse_timestamp(data['observed'])>=stamp(days[0],'open')):
        raise ValueError('Unverified comparison')
    return days


def history(root):
    rows = []
    entry = None
    for i,day in enumerate(calendar(root)):
        path = root/ROOT/(day['date']+'.json')
        if not path.exists():
            break
        record = load(path)
        if (record['registration']!=PIN or record['date']!=day['date'] or
                parse_timestamp(record['checked'])<point(day)+timedelta(minutes=16)):
            raise ValueError('Unexpected quote checkpoint')
        quotes = record.get('quotes')
        if i==0:
            entry = quotes
            if not entry:
                return [dict(Date=day['date'],Status='Entry unavailable')]
            rows.append(dict(Date=day['date'],Status='Entry captured'))
        elif not quotes:
            rows.append(dict(Date=day['date'],Status='Mark unavailable'))
        else:
            returns = score(entry,quotes)
            rows.append(dict(Date=day['date'],Status='Final' if i==PLAN['sessions'] else 'Interim',
                             **{k:round(v*100,4) for k,v in returns.items()}))
    return rows


def cycle(root=Path('.')):
    days = calendar(root)
    rows = history(root)
    if rows and rows[0]['Status']=='Entry unavailable':
        return True
    pending = days[len(rows):]
    if not pending:
        return True
    if utc_now()<point(pending[0])+timedelta(minutes=16):
        return False
    broker,market = clients()
    if market.feed!=PLAN['feed'] or broker.calendar(days[0]['date'],days[-1]['date'])!=days:
        raise ValueError('Calendar or feed mismatch')
    clock = parse_timestamp(broker.clock()['timestamp'])
    if abs((clock-utc_now()).total_seconds())>30:
        raise ValueError('Clock mismatch')
    for day in pending:
        if min(clock,utc_now())<point(day)+timedelta(minutes=16):
            break
        record = dict(date=day['date'],registration=PIN)
        try:
            record['quotes'] = boundary(market,point(day),PLAN['quotes'],PLAN['symbols'])
        except MissingQuote as exc:
            record['missing'] = str(exc)
        record['checked'] = utc_now().isoformat()
        store(root/ROOT/(day['date']+'.json'),record)
        if day==days[0] and 'missing' in record:
            return True
        sleep(1)
    return len(history(root))==len(days)


if __name__=='__main__':
    if '--register' in sys.argv:
        register()
    else:
        while True:
            try:
                done = cycle()
                from .open_distributions import refresh
                refresh(Path('.'),clients()[1])
                print(utc_now().isoformat(),history(Path('.'))[-1:] or 'Waiting for entry',flush=True)
                if done or '--watch' not in sys.argv:
                    break
            except Exception as exc:
                if '--watch' not in sys.argv:
                    raise
                print(utc_now().isoformat(),type(exc).__name__,flush=True)
            sleep(300)
