"""Indicative option skew for research, never an order input."""
from datetime import date, datetime, timedelta
import json
import math
import re
from urllib.parse import urlencode

from .strategy_experiment import NY, digest
from .timeutils import parse_timestamp, utc_now


def expiry(day):
    dates = [day+timedelta(days=n) for n in range(12,50)]
    return min((d for d in dates if d.weekday()==4 and 15<=d.day<=21),
               key=lambda d:abs((d-day).days-30))


def skew(symbol, expiration, close, observed, snapshots):
    prefix = symbol+expiration.strftime('%y%m%d')
    sides = {'P':[], 'C':[]}
    for contract, row in snapshots.items():
        if not re.fullmatch(re.escape(prefix)+'[PC][0-9]{8}', contract):
            continue
        side = contract[len(prefix)]
        quote = row.get('latestQuote') or {}
        try:
            stamp = parse_timestamp(quote.get('t'))
            bid, ask = float(quote['bp']), float(quote['ap'])
            delta, iv = float(row['greeks']['delta']), float(row['impliedVolatility'])
        except (KeyError,TypeError,ValueError):
            continue
        if not stamp or not close-timedelta(minutes=5)<=stamp<=min(observed,close+timedelta(minutes=16)):
            continue
        if not (0 < bid <= ask and math.isfinite(ask) and 0 < iv < 5):
            continue
        spread = 2*(ask-bid)/(ask+bid)
        signed = delta if side=='C' else -delta
        if spread > .15 or not .20<=signed<=.30:
            continue
        sides[side].append((abs(signed-.25),contract,stamp,signed,iv))
    pairs = [(p[0]+c[0],p,c) for p in sides['P'] for c in sides['C']
             if abs(p[3]-c[3])<=.03 and abs((p[2]-c[2]).total_seconds())<=60]
    if not pairs:
        return dict(status='insufficient_quotes')
    _, put, call = min(pairs)
    return dict(status='measured',put=put[1],call=call[1],put_iv=put[4],call_iv=call[4],
                skew_points=100*(put[4]-call[4]))


def capture_options(root, market, saved, broker):
    r = saved['payload']['result']
    day = date.fromisoformat(r['day'])
    symbols = sorted({r['target'],r['original'],'SPY'}-{None})
    expiration = expiry(day)
    directory = root/'research_runs'/'indicative-skew-v1'
    directory.mkdir(parents=True, exist_ok=True)
    path = directory/(r['day']+'.json')
    if not path.exists():
        session, = broker.calendar(r['day'],r['day'])
        close = datetime.fromisoformat(session['date']+'T'+session['close']).replace(tzinfo=NY)
        query = urlencode(dict(feed='indicative',expiration_date=expiration.isoformat(),limit=1000))
        raw, results = {}, {}
        for symbol in symbols:
            page = market._get('/v1beta1/options/snapshots/'+symbol+'?'+query)
            raw[symbol] = page
            results[symbol] = (dict(status='incomplete_chain') if page.get('next_page_token') else
                               skew(symbol,expiration,close,utc_now(),page['snapshots']))
        observed = utc_now()
        if observed>=parse_timestamp(saved['payload']['next_open']):
            raise ValueError('Forecast window closed')
        data = dict(forecast=saved['sha'],feed='indicative',expiration=expiration.isoformat(),
                    observed=observed.isoformat(),results=results,raw=raw)
        with path.open('x',encoding='utf8') as stream:
            json.dump(dict(data=data,sha=digest(data)),stream,allow_nan=False)
    archive = json.loads(path.read_text(encoding='utf8'))
    data = archive['data']
    if digest(data)!=archive['sha'] or data['forecast']!=saved['sha']:
        raise ValueError('Options evidence mismatch')
    return dict(expiration=data['expiration'],results=data['results'],observed=data['observed'])
