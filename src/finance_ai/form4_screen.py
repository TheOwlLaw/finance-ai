"""Read-only premarket Form 4 shortlist using five prior full quote pairs."""
from datetime import timedelta
import json
from pathlib import Path
import sys
from time import sleep
from uuid import uuid4

from .afternoon_breadth import load, store
from .form4_followup import paired
from .form4_forward import clients
from .form4_intake import LINK, report
from .form4_liquidity import sample
from .leadership_forward import stamp
from .strategy_experiment import NY
from .timeutils import parse_timestamp, utc_now

ROOT = Path('research_runs/form4-screen-v1')
BUFFER = timedelta(minutes=15)


def eligible(rows, calendar, now, mapping):
    start = stamp(calendar[-2],'open')-BUFFER
    end = stamp(calendar[-1],'open')-BUFFER
    picks = {}
    for row in rows:
        pub, checked = (parse_timestamp(row[k]) for k in ('Published UTC','Screened UTC'))
        if not start<=pub<=checked<=now or checked>=end:
            continue
        link = LINK.fullmatch(row['SEC'])
        s = row['Symbol']
        if s=='SPY' or not link or mapping.get(s)!={int(link[1])}:
            continue
        picks.setdefault(s,{})[link[2]] = row['Screened UTC']
    return picks


def assess(symbol, asset, days):
    if len(days)!=5 or asset['symbol']!=symbol:
        raise ValueError('Incomplete or mismatched asset')
    count = paired(days,symbol)
    reasons = []
    if not asset['tradable']:
        reasons.append('Not tradable')
    if not asset['fractionable']:
        reasons.append('No fractional shares')
    if count<3:
        reasons.append('Insufficient quote coverage')
    return dict(Symbol=symbol, Passes=count, Result=', '.join(reasons) or 'Review')


def cache(path, make):
    if not path.exists():
        temp = path.with_suffix('.'+uuid4().hex+'.tmp')
        store(temp,make())
        temp.rename(path)
    return load(path)


def cycle():
    broker, market = clients()
    clock = broker.clock()
    now = utc_now()
    if abs((now-parse_timestamp(clock['timestamp'])).total_seconds())>30:
        raise ValueError('Clock mismatch')
    opening = parse_timestamp(clock['next_open']).astimezone(NY)
    if clock['is_open'] or now>=opening-BUFFER:
        return
    calendar = broker.calendar((opening.date()-timedelta(days=16)).isoformat(),opening.date().isoformat())[-6:]
    dates = [r['date'] for r in calendar]
    if len(calendar)!=6 or dates!=sorted(set(dates)) or stamp(calendar[-1],'open')!=opening:
        raise ValueError('Calendar mismatch')
    if now<stamp(calendar[-2],'close')+timedelta(minutes=16):
        return
    mapping = {}
    for item in json.loads(Path('data/ownership_tickers.json').read_bytes()).values():
        mapping.setdefault(item['ticker'],set()).add(int(item['cik_str']))
    picks = eligible(report(Path('.'))[2],calendar,now,mapping)
    folder = ROOT/dates[-1]
    folder.mkdir(parents=True,exist_ok=True)
    rows = []
    for s in sorted(picks):
        if utc_now()>=opening-BUFFER:
            return
        def fetch():
            asset = broker.asset(s)
            days = {}
            for session in calendar[:-1]:
                pair = days[session['date']] = {}
                for label,when in [('Entry',stamp(session,'open')+timedelta(minutes=5)),
                                   ('Exit',stamp(session,'close')-timedelta(seconds=5))]:
                    spy = cache(folder/(session['date']+label+'.json'),
                                lambda: sample(market,when,['SPY']))
                    pair[label] = dict(sample(market,when,[s]),**spy)
                sleep(.5)
            return dict(days=days,asset={k:asset[k] for k in ('symbol','tradable','fractionable')})
        try:
            evidence = cache(folder/(s+'.json'),fetch)
            if sorted(evidence['days'])!=dates[:-1]:
                raise ValueError('Date mismatch')
            row = assess(s,**evidence)
        except Exception as exc:
            row = dict(Symbol=s,Passes=None,Result='Unavailable '+type(exc).__name__)
        rows.append(dict(row,Filings=len(picks[s])))
        print(row,flush=True)
    checked = utc_now()
    if checked>=opening-BUFFER:
        return
    temp = ROOT/(uuid4().hex+'.tmp')
    store(temp,dict(session=dates[-1],checked=checked.isoformat(),picks=picks,rows=rows))
    temp.replace(ROOT/'latest.json')


if __name__=='__main__':
    if '--watch' in sys.argv:
        while True:
            try:
                cycle()
                print(utc_now().isoformat(),'checked',flush=True)
            except Exception as exc:
                print(utc_now().isoformat(),type(exc).__name__,flush=True)
            sleep(900)
    else:
        cycle()
