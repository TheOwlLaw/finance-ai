"""Pre-entry Form 4 feasibility check, separate from the registered daily returns."""
from datetime import timedelta
import json
from pathlib import Path
from statistics import median

from .form4_forward import DIRECTORY, PIN, clients
from .inventory_quotes import MissingQuote, boundary
from .leadership_forward import stamp
from .strategy_experiment import digest
from .timeutils import parse_timestamp, utc_now

OUT = Path('research_runs/form4-liquidity')
LIMITS = dict(max_age_seconds=15,max_spread_bps=20000,max_skew_seconds=5)


def sample(market, when, symbols):
    if market.feed != 'sip':
        raise ValueError('Expected SIP')
    quotes = {}
    for s in symbols:
        try:
            quotes[s] = boundary(market, when, LIMITS, (s,))[s]
        except MissingQuote as exc:
            quotes[s] = dict(error=str(exc))
    return quotes


def inspect(q, benchmark):
    if 'error' in q:
        return None, False
    spread = 20000*(q['ask']-q['bid'])/(q['ask']+q['bid'])
    synced = 'error' not in benchmark and abs(
        (parse_timestamp(q['time'])-parse_timestamp(benchmark['time'])).total_seconds())<=5
    return spread, synced and spread<=15


def summary(data):
    rows = []
    for symbol, asset in data['assets'].items():
        row = dict(Symbol=symbol, Tradable=asset['tradable'], Fractional=asset['fractionable'])
        for label in ('Entry','Exit'):
            checks = [inspect(d[label][symbol],d[label]['SPY']) for d in data['days'].values()]
            values = [v for v,_ in checks if v is not None]
            row[label+' quotes'] = len(values)
            row[label+' median bp'] = round(median(values),2) if values else None
            row[label+' passes'] = sum(ok for _,ok in checks)
        rows.append(row)
    return rows


def main():
    record = json.loads((DIRECTORY/'registration.json').read_bytes())
    payload = record['payload']
    if digest(payload)!=PIN or record['sha']!=PIN:
        raise ValueError('Registration mismatch')
    broker, market = clients()
    first = stamp(payload['calendar'][0],'open')
    calendar = broker.calendar((first.date()-timedelta(days=16)).isoformat(),first.date().isoformat())
    prior = calendar[-6:-1]
    if (len(prior)!=5 or calendar[-1]!=payload['calendar'][0] or
            not stamp(prior[-1],'close')+timedelta(minutes=16)<=utc_now()<first):
        raise ValueError('Outside pre-entry period')
    symbols = [*payload['plan']['issuers'],'SPY']
    assets = {}
    for s in symbols:
        a = broker.asset(s)
        if a['symbol']!=s:
            raise ValueError('Asset mismatch')
        assets[s] = {k:a[k] for k in ('tradable','fractionable')}
        print(s,assets[s],flush=True)
    days = {}
    for day in prior:
        days[day['date']] = dict(Entry=sample(market,stamp(day,'open')+timedelta(minutes=5),symbols),
                                 Exit=sample(market,stamp(day,'close')-timedelta(seconds=5),symbols))
        print(day['date'],flush=True)
    now = utc_now()
    if now>=first:
        raise ValueError('Late review')
    data = dict(registration=PIN,assets=assets,days=days,checked=now.isoformat())
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'prior.json').open('x') as f:
        json.dump(dict(payload=data,sha=digest(data)),f,allow_nan=False)
    print(summary(data))


PRIOR = '2e9d7cdf91555e348359b71032ba3df53390a777b451afdf0ae1ee40be90d2e1'


def read(root, name):
    record = json.loads((root/OUT/name).read_bytes())
    data = record['payload']
    if (record['sha']!=digest(data) or data['registration']!=PIN
            or (name=='prior.json' and record['sha']!=PRIOR)):
        raise ValueError('Unexpected liquidity evidence')
    return data


def simulate(assets, entry, exit_quotes=None, *, allocation=25):
    # No reallocations. A failed stock entry stays in cash for the full period.
    if not inspect(entry['SPY'],entry['SPY'])[1]:
        return dict(status='No valid benchmark entry')
    positions = {}
    for s, asset in assets.items():
        if s=='SPY' or not asset['tradable'] or not inspect(entry[s],entry['SPY'])[1]:
            continue
        units = allocation / entry[s]['ask']
        qty = units if asset['fractionable'] else int(units)
        if qty:
            positions[s] = qty
    cash = 100-sum(q*entry[s]['ask'] for s,q in positions.items())
    result = dict(positions=positions,cash=cash,status='Waiting for exit')
    if exit_quotes is None:
        return result
    for s in ['SPY',*positions]:
        if not inspect(exit_quotes[s],exit_quotes['SPY'])[1]:
            return dict(result,status='Unpriced exit for '+s)
    value = cash+sum(q*exit_quotes[s]['bid'] for s,q in positions.items())
    benchmark = 100*exit_quotes['SPY']['bid']/entry['SPY']['ask']
    return dict(result,status='Measured' if positions else 'All cash',value=value,
                benchmark=benchmark,gap=value-benchmark)


def check(root, market=None):
    prior = read(root,'prior.json')
    record = json.loads((root/DIRECTORY/'registration.json').read_bytes())
    if record['sha']!=PIN or digest(record['payload'])!=PIN:
        raise ValueError('Unexpected basket')
    calendar = record['payload']['calendar']
    points = []
    now = utc_now()
    for name, when in [('entry.json',stamp(calendar[0],'open')+timedelta(minutes=5)),
                       ('exit.json',stamp(calendar[-1],'close')-timedelta(seconds=5))]:
        path = root/OUT/name
        due = when+timedelta(minutes=16)
        if now<due:
            break
        if not path.exists():
            if market is None:
                break
            quotes = sample(market,when,prior['assets'])
            data = dict(registration=PIN,quotes=quotes,when=when.isoformat(),checked=utc_now().isoformat())
            with path.open('x') as f:
                json.dump(dict(payload=data,sha=digest(data)),f,allow_nan=False)
        data = read(root,name)
        if data['when']!=when.isoformat() or parse_timestamp(data['checked'])<due:
            raise ValueError('Wrong quote boundary')
        points.append(data['quotes'])
    result = simulate(prior['assets'],*points) if points else dict(status='Waiting for entry quotes')
    return summary(prior), result, len(points)==2


if __name__=='__main__':
    import sys
    from time import sleep
    if '--watch' in sys.argv:
        while True:
            try:
                _, result, done = check(Path('.'),clients()[1])
                print(utc_now().isoformat(),result['status'],flush=True)
                if done:
                    break
            except Exception as exc:
                print(utc_now().isoformat(),type(exc).__name__,flush=True)
            sleep(900)
    else:
        main()
