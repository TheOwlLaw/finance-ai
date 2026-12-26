"""Separate delayed quote diagnostic for the registered Array Digital comparison."""
from datetime import timedelta
import json
from pathlib import Path
import sys
from time import sleep
from uuid import uuid4

from .config import Settings
from .inventory_quotes import boundary, MissingQuote
from .leadership_forward import refresh_registered, stamp
from .ownership_forward import score
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import digest
from .timeutils import parse_timestamp, utc_now

PIN = '0c148cad4747c283220e09e60ca93d0644e794539bb9528e11e894e6a72246ec'
NAME = 'array-ownership-v1'
FUNDS = ('AD','SPY')
LIMITS = dict(max_age_seconds=15,max_spread_bps=20000,max_skew_seconds=5)
CAP = 15
OUT = Path('research_runs/array-quote-review')


def snapshot(market, when):
    if market.feed != 'sip':
        raise ValueError('SIP required')
    try:
        quotes = boundary(market, when, LIMITS, FUNDS)
    except MissingQuote as exc:
        return dict(time=when.isoformat(), error=str(exc), passed=False)
    spreads = {s:10000*(q['ask']-q['bid'])/q['mid'] for s,q in quotes.items()}
    return dict(time=when.isoformat(), quotes=quotes, spreads=spreads,
                passed=all(v<=CAP for v in spreads.values()))


def compare(first, last):
    if 'error' in first or 'error' in last:
        return dict(passed=False)
    moves = {s:last['quotes'][s]['bid']/first['quotes'][s]['ask']-1 for s in FUNDS}
    return dict(passed=first['passed'] and last['passed'], returns=moves,
                excess=moves['AD']-moves['SPY'])


def review(market, calendar, now, directory):
    points = [('entry',stamp(calendar[0],'open')+timedelta(minutes=5)),
              ('exit',stamp(calendar[-1],'close')-timedelta(seconds=5))]
    result = {}
    for name, when in points:
        if now < when+timedelta(minutes=16):
            continue
        path = directory/(name+'.json')
        if not path.exists():
            data = dict(registration=PIN, checked=now.isoformat(), point=snapshot(market,when))
            with path.open('x') as f:
                json.dump(dict(payload=data,sha=digest(data)),f,allow_nan=False)
        record = json.loads(path.read_bytes())
        data = record['payload']
        if (digest(data)!=record['sha'] or data['registration']!=PIN
                or data['point']['time']!=when.isoformat()
                or not when+timedelta(minutes=16)<=parse_timestamp(data['checked'])<=now):
            raise ValueError('Unexpected quote evidence')
        result[name] = data['point']
    if 'exit' in result:
        result['comparison'] = compare(result['entry'],result['exit'])
    return result


def cycle():
    record = json.loads((Path('research_runs')/NAME/'registration.json').read_bytes())
    payload = record['payload']
    if digest(payload)!=PIN or record['sha']!=PIN:
        raise ValueError('Unexpected registration')
    plan, calendar = payload['plan'],payload['calendar']
    cfg = Settings.from_env()
    auth = cfg.alpaca_api_key,cfg.alpaca_secret_key
    market = AlpacaMarketData(*auth,feed='sip')
    broker = AlpacaPaperBroker(*auth)
    OUT.mkdir(parents=True,exist_ok=True)
    now = utc_now()
    quotes = review(market,calendar,now,OUT)
    bars = refresh_registered(Path('.'),broker,market,plan,NAME,PIN,funds=FUNDS,score=score)
    data = dict(checked=now.isoformat(),quotes=quotes,bars=bars)
    temp = OUT/(uuid4().hex+'.tmp')
    temp.write_text(json.dumps(dict(payload=data,sha=digest(data)),allow_nan=False))
    temp.replace(OUT/'latest.json')
    print(now.isoformat(),bars['status'],bars['completed'],list(quotes),flush=True)
    return bars['status']=='complete' and 'comparison' in quotes


def latest(root):
    path = root/OUT/'latest.json'
    if not path.exists():
        return None
    record = json.loads(path.read_bytes())
    data = record['payload']
    if digest(data)!=record['sha'] or data['bars']['registration']!=PIN:
        raise ValueError('Review mismatch')
    return data


if __name__=='__main__':
    if '--watch' not in sys.argv:
        cycle()
    else:
        while True:
            try:
                if cycle():
                    break
            except Exception as exc:
                print(utc_now().isoformat(),type(exc).__name__,flush=True)
            sleep(900)
