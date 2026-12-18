"""Aligned historical quotes for inventory research, never order execution."""
from datetime import datetime, timedelta
import json
import math
from pathlib import Path
from urllib.parse import urlencode

from .config import Settings
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import NY, digest
from .timeutils import parse_timestamp, utc_now


class MissingQuote(ValueError):
    pass


def boundary(market, when, plan, symbols=('DBC','SPY')):
    query = urlencode(dict(feed='sip',sort='desc',limit=1,
        start=(when-timedelta(seconds=plan['max_age_seconds'])).isoformat(),
        end=(when-timedelta(microseconds=1)).isoformat()))
    quotes = {}
    stamps = []
    for symbol in symbols:
        rows = market._get('/v2/stocks/'+symbol+'/quotes?'+query)['quotes']
        if not rows:
            raise MissingQuote(symbol+' missing')
        q, = rows
        stamp = parse_timestamp(q['t'])
        if not stamp or not 0<(when-stamp).total_seconds()<=plan['max_age_seconds']:
            raise MissingQuote(symbol+' time')
        bid,ask = q['bp'],q['ap']
        if not all(math.isfinite(v) and v>0 for v in (bid,ask,q['bs'],q['as'])) or ask<bid:
            raise MissingQuote(symbol+' market')
        mid = (bid+ask)/2
        if (ask-bid)*10000/mid>plan['max_spread_bps']:
            raise MissingQuote(symbol+' spread')
        stamps.append(stamp)
        quotes[symbol] = dict(bid=bid,ask=ask,mid=mid,time=q['t'],sha=digest(q))
    if (max(stamps)-min(stamps)).total_seconds()>plan['max_skew_seconds']:
        raise MissingQuote('timestamp skew')
    return quotes


def evaluate(call,broker,market,now,plan):
    entry = parse_timestamp(call['entry'])
    end = entry+timedelta(hours=1)
    if now<end+timedelta(minutes=16):
        return None
    day = entry.astimezone(NY).date().isoformat()
    calendar = broker.calendar(day,day)
    if len(calendar)!=1 or calendar[0]['date']!=day or market.feed!='sip':
        raise ValueError('Unverified calendar or feed')
    def at(key):
        return datetime.fromisoformat(day+'T'+calendar[0][key]).replace(tzinfo=NY)
    result = dict(call=call,plan=digest(plan),checked=now.isoformat())
    if not at('open')<entry<end<=at('close'):
        return dict(result,status='outside_session')
    try:
        first = boundary(market,entry,plan)
        last = boundary(market,end,plan)
    except MissingQuote as error:
        return dict(result,status='unavailable',reason=str(error))
    def gap(left,right):
        return last['DBC'][right]/first['DBC'][left]-last['SPY'][right]/first['SPY'][left]
    return dict(result,status='measured',first=first,last=last,mid=gap('mid','mid'),cross=gap('ask','bid'))


def collect(root,calls,broker,market,now):
    plan = json.loads((root/'config/eia_paired_quotes_v1.json').read_bytes())
    directory = root/'research_runs'/plan['id']
    directory.mkdir(parents=True,exist_ok=True)
    measured, excluded, waiting = [], 0, 0
    attempted = False
    for call in calls:
        path = directory/(call['week']+'.json')
        if not path.exists() and not attempted:
            row = evaluate(call,broker,market,now,plan)
            if row:
                attempted = True
                with path.open('x') as f:
                    json.dump(dict(result=row,sha=digest(row)),f,allow_nan=False)
        if not path.exists():
            waiting += 1
            continue
        record = json.loads(path.read_bytes())
        row = record['result']
        if (digest(row)!=record['sha'] or row['call']!=call or row['plan']!=digest(plan)
                or not parse_timestamp(call['entry'])+timedelta(minutes=76)<=parse_timestamp(row['checked'])<=now):
            raise ValueError('Unverified quote evidence')
        if row['status']=='measured':
            measured.append(row)
        elif row['status'] in ('unavailable','outside_session'):
            excluded += 1
        else:
            raise ValueError('Unexpected quote status')
    groups = {}
    for name in ('above','below'):
        rows = [r for r in measured if r['call']['group']==name]
        groups[name] = dict(n=len(rows), **{k:sum(r[k] for r in rows)/len(rows) if rows else None
                                          for k in ('mid','cross')})
    return dict(measured=len(measured),excluded=excluded,waiting=waiting,groups=groups)


if __name__=='__main__':
    plan = json.loads(Path('config/eia_paired_quotes_v1.json').read_bytes())
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    broker,market = AlpacaPaperBroker(*auth),AlpacaMarketData(*auth,'sip')
    for i in range(8):
        stamp = datetime(2026,12,9,10,46,tzinfo=NY)-timedelta(days=7*i)
        row = evaluate(dict(entry=stamp.isoformat()),broker,market,utc_now(),plan)
        print(stamp.date(),row['status'],row.get('reason'),row.get('mid'),row.get('cross'),flush=True)
