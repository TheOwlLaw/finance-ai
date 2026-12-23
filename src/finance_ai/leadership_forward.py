"""Register before the declared first open and measure completed sessions only."""
from datetime import datetime, timedelta
import json
from pathlib import Path

from .config import Settings
from .insider_experiment import daily_prices
from .leadership_mix import FUNDS, measure
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import NY, digest
from .timeutils import parse_timestamp, utc_now


def stamp(day,key):
    return datetime.fromisoformat(day['date']+'T'+day[key]).replace(tzinfo=NY)


def evaluate(plan, calendar, directory, market, now, *, funds=FUNDS, score=measure):
    dates = [d['date'] for d in calendar]
    if (len(dates)!=plan['sessions'] or dates!=sorted(set(dates)) or dates[0]!=plan['first']
            or dates[-1]!=plan['last'] or plan['orders'] is not False or market.feed!=plan['feed']):
        raise ValueError('comparison policy or calendar mismatch')
    opening = stamp(calendar[0],'open')
    directory.mkdir(parents=True,exist_ok=True)
    path = directory/'registration.json'
    if not path.exists():
        if now>=opening:
            raise ValueError('registration window closed')
        payload = dict(plan=plan,calendar=calendar,observed=now.isoformat())
        with path.open('x') as stream:
            json.dump(dict(payload=payload,sha=digest(payload)),stream)
    record = json.loads(path.read_bytes())
    p = record['payload']
    if (record['sha']!=digest(p) or p['plan']!=plan or p['calendar']!=calendar
            or not parse_timestamp(p['observed'])<=now or parse_timestamp(p['observed'])>=opening):
        raise ValueError('registration mismatch')
    done = [d for d in calendar if stamp(d,'close')+timedelta(minutes=16)<=now]
    result = dict(registration=record['sha'],completed=len(done),total=len(calendar))
    if not done:
        return result
    days = dates[:len(done)]
    dest = directory/(days[-1]+'.json')
    if dest.exists():
        evidence = json.loads(dest.read_bytes())
        checked = evidence.get('checked')
        due = stamp(done[-1], 'close') + timedelta(minutes=16)
        if not isinstance(checked, str) or not due <= parse_timestamp(checked) <= now:
            raise ValueError('invalid archive check time')
        if evidence['registration']!=record['sha'] or evidence['sha']!=digest(evidence['raw']):
            raise ValueError('archived bars mismatch')
        raw = evidence['raw']
    else:
        raw = market.daily_bars_batch(funds,days[0],stamp(done[-1],'close').isoformat())
    prices = {s:daily_prices(raw[s]) for s in funds}
    if any(sorted(v)!=days for v in prices.values()):
        raise ValueError('missing or unexpected sessions')
    result.update(score(days,prices,plan['bps']))
    if not dest.exists():
        with dest.open('x') as stream:
            json.dump(dict(registration=record['sha'],raw=raw,sha=digest(raw),checked=now.isoformat()),stream)
    return result


REGISTRATION = 'aff4c09a3860d7699951b4440e1ebe4b8c425b961cbaf1af4cee5efa0cef2bd2'


def refresh(root,broker,market):
    plan = json.loads((root/'config/leadership_mix_forward_v1.json').read_bytes())
    return refresh_registered(root,broker,market,plan,'leadership-mix-forward-v1',REGISTRATION)


def refresh_registered(root,broker,market,plan,name,registration,**options):
    directory = root/'research_runs'/name
    path = directory/'registration.json'
    if not path.exists():
        return None
    record = json.loads(path.read_bytes())
    if digest(record['payload'])!=registration or record['sha']!=registration or record['payload']['plan']!=plan:
        raise ValueError('unexpected forward registration')
    calendar = record['payload']['calendar']
    now = utc_now()
    done = [d for d in calendar if stamp(d,'close')+timedelta(minutes=16)<=now]
    if done and not (directory/(done[-1]['date']+'.json')).exists():
        if broker.calendar(plan['first'],plan['last']) != calendar:
            raise ValueError('broker calendar changed')
        checked = parse_timestamp(broker.clock()['timestamp'])
        if abs((utc_now()-checked).total_seconds())>30:
            raise ValueError('broker clock mismatch')
        now = min(now,checked)
    report = evaluate(plan,calendar,directory,market,now,**options)
    n = report['completed']
    report.update(status='complete' if n==len(calendar) else 'tracking',
                  through=calendar[n-1]['date'] if n else None,
                  next_check=(stamp(calendar[n],'close')+timedelta(minutes=16)).isoformat()
                  if n<len(calendar) else None)
    return report


def main():
    plan = json.loads(Path('config/leadership_mix_forward_v1.json').read_bytes())
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    broker = AlpacaPaperBroker(*auth)
    calendar = broker.calendar(plan['first'],plan['last'])
    market = AlpacaMarketData(*auth,feed=plan['feed'])
    clock = parse_timestamp(broker.clock()['timestamp'])
    if abs((utc_now()-clock).total_seconds())>30:
        raise ValueError('broker clock mismatch')
    print(evaluate(plan,calendar,Path('research_runs')/plan['id'],market,clock))


if __name__=='__main__':
    main()
