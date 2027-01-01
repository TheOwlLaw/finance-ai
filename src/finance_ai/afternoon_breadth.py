"""Prospective afternoon breadth comparison. Historical data and calendar reads only."""
from datetime import datetime, timedelta
import json
from pathlib import Path
import sys
import time
from math import isfinite

from .config import Settings
from .inventory_quotes import boundary, MissingQuote
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import NY, digest
from .timeutils import parse_timestamp, utc_now

ROOT = Path('research_runs/afternoon-breadth-v1')
SECTORS = 'XLB XLC XLE XLF XLI XLK XLP XLRE XLU XLV XLY'.split()
FUNDS = ('SPY','RSP','QQQ')
LIMITS = dict(max_age_seconds=15,max_spread_bps=15,max_skew_seconds=5)


def at(day,clock):
    return datetime.fromisoformat(day+'T'+clock).replace(tzinfo=NY)


def predict(first,last):
    moves = {}
    for s in SECTORS+['SPY']:
        a,b = first[s],last[s]
        if not all(isfinite(x) and x>0 for x in (a,b)):
            raise ValueError('Invalid open')
        moves[s] = b/a-1
    count = sum(moves[s]>moves['SPY'] for s in SECTORS)
    return dict(leaders=count,target='RSP' if count>=6 else 'QQQ')


def store(path,data):
    with path.open('x') as stream:
        json.dump(dict(payload=data,sha=digest(data)),stream,allow_nan=False)


def load(path):
    record = json.loads(path.read_bytes())
    if record['sha']!=digest(record['payload']):
        raise ValueError('Archive mismatch')
    return record['payload']


def validate(call,day):
    observed = parse_timestamp(call['observed'])
    if (call['day']!=day or not at(day,'12:17')<=observed<at(day,'12:45')
            or call['rule']!=[SECTORS,6,'13:00','15:50',LIMITS]
            or predict(call['first'],call['last'])!=call['prediction']):
        raise ValueError('Invalid registration')


def register(day,broker,market):
    path = ROOT/(day+'.json')
    if path.exists():
        validate(load(path),day)
        return
    calendar = broker.calendar(day,day)
    if not calendar or at(day,calendar[0]['close'])<at(day,'16:00'):
        return
    if len(calendar)!=1 or calendar[0]['date']!=day or at(day,calendar[0]['open'])!=at(day,'09:30'):
        raise ValueError('Unexpected calendar')
    def prices(clock):
        start = at(day,clock)
        raw = market.adjusted_minutes_batch(SECTORS+['SPY'],start.isoformat(),(start+timedelta(seconds=59)).isoformat())
        values = {}
        for s in SECTORS+['SPY']:
            row, = raw[s]
            if parse_timestamp(row['t'])!=start:
                raise ValueError('Missing minute')
            values[s] = row['o']
        return values
    first,last = prices('09:35'),prices('12:00')
    prediction = predict(first,last)
    clock = broker.clock()
    now = utc_now()
    if not clock['is_open'] or abs((parse_timestamp(clock['timestamp'])-now).total_seconds())>30:
        raise ValueError('Clock mismatch')
    call = dict(day=day,observed=now.isoformat(),prediction=prediction,first=first,last=last,
                rule=[SECTORS,6,'13:00','15:50',LIMITS],calendar=calendar)
    validate(call,day)
    store(path,call)
    print(day,prediction,now.isoformat(),flush=True)


def score(call,market,now):
    day = call['day']
    validate(call,day)
    end = at(day,'15:50')
    if now<end+timedelta(minutes=16):
        return None
    try:
        first = boundary(market,at(day,'13:00'),LIMITS,FUNDS)
        last = boundary(market,end,LIMITS,FUNDS)
    except MissingQuote as exc:
        return dict(status='unavailable',reason=str(exc),registration=digest(call))
    returns = {s:last[s]['bid']/first[s]['ask']-1 for s in FUNDS}
    gap = returns[call['prediction']['target']]-returns['SPY']
    return dict(status='measured',registration=digest(call),first=first,last=last,returns=returns,gap=gap)


def cycle():
    ROOT.mkdir(parents=True,exist_ok=True)
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    market = AlpacaMarketData(*auth,feed='sip')
    now = utc_now()
    day = now.astimezone(NY).date().isoformat()
    if at(day,'12:17')<=now<at(day,'12:45'):
        register(day,AlpacaPaperBroker(*auth),market)
    for path in sorted(ROOT.glob('????-??-??.json')):
        out = path.with_suffix('.score.json')
        if not out.exists():
            result = score(load(path),market,now)
            if result:
                store(out,result)
                print(path.stem,result['status'],flush=True)
    print(now.isoformat(),'checked',flush=True)


if __name__=='__main__':
    if '--watch' not in sys.argv:
        cycle()
    else:
        while True:
            try:
                cycle()
            except Exception as error:
                print(utc_now().isoformat(),type(error).__name__,flush=True)
            time.sleep(300)
