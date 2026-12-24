"""Retrospective analyst target screen. No trial ledger access or order submission."""
from datetime import datetime, timedelta
from statistics import fmean
import json
from pathlib import Path
from urllib.parse import urlencode

from .config import Settings
from .headline_study import target_change, target_policy
from .insider_experiment import daily_prices
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import NY, digest
from .timeutils import parse_timestamp

START = '2026-11-01'
END = '2026-12-11'
THROUGH = '2026-12-15'


def download(market, plan, *, start=START, end=END):
    query = dict(symbols=','.join(sorted(plan['issuers'])), limit=50, sort='asc',
                 start=start+'T00:00:00Z', end=end+'T00:00:00Z', include_content='false')
    seen, rows = set(), []
    for _ in range(100):
        page = market._get('/v1beta1/news?'+urlencode(query))
        rows.extend(page['news'])
        token = page.get('next_page_token')
        if not token:
            return rows
        if token in seen:
            raise ValueError('Repeated news cursor')
        seen.add(token)
        query['page_token'] = token
    raise ValueError('Incomplete news history')


def signals(rows, plan, calendar, *, start=START, end=END):
    opens = [(datetime.fromisoformat(s['date']+'T'+s['open']).replace(tzinfo=NY), s['date'])
             for s in calendar]
    calls = {}
    for row in rows:
        tags = row.get('symbols') or []
        if len(tags)!=1 or tags[0] not in plan['issuers']:
            continue
        direction = target_change(plan, tags[0], row['headline'])
        if not direction:
            continue
        created = parse_timestamp(row['created_at'])
        updated = parse_timestamp(row.get('updated_at'))
        if not created or not updated or updated < created or updated > created+timedelta(hours=6):
            continue
        if not parse_timestamp(start+'T00:00:00Z') <= created < parse_timestamp(end+'T00:00:00Z'):
            continue
        ready = created+timedelta(hours=6, minutes=15)
        day = next(d for opening,d in opens if opening>=ready)
        key = (day,tags[0])
        call = (ready,str(row['id']),direction)
        if key not in calls or call[:2] < calls[key][:2]:
            calls[key] = call
    return calls


def summarize(calls, prices):
    by_day = {'up': {}, 'down': {}}
    for (day, symbol), (_, _, direction) in sorted(calls.items()):
        stock, spy = prices[symbol][day], prices['SPY'][day]
        excess = stock['c']*.999/(stock['o']*1.001) - spy['c']/spy['o']
        by_day[direction].setdefault(day, []).append(excess)
    summary = {}
    for direction, days in by_day.items():
        values = [fmean(v) for v in days.values()]
        summary[direction] = dict(n=sum(map(len,days.values())), sessions=len(days),
                                  mean_bp=fmean(values)*10000 if values else None,
                                  winning_sessions=sum(v>0 for v in values))
    shared = sorted(by_day['up'].keys() & by_day['down'].keys())
    gaps = [fmean(by_day['up'][d])-fmean(by_day['down'][d]) for d in shared]
    summary['matched'] = dict(sessions=len(shared), up_better=sum(g>0 for g in gaps),
                              gap_bp=fmean(gaps)*10000 if gaps else None)
    return summary


if __name__ == '__main__':
    root = Path('research_runs/target-delay-screen-v1')
    root.mkdir(exist_ok=True,parents=True)
    plan = json.loads(Path('config/issuer_headline_v2.json').read_bytes())
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    market = AlpacaMarketData(*auth,'sip',timeout=30)
    broker = AlpacaPaperBroker(*auth)
    path = root/'news.json'
    if not path.exists():
        rows = download(market,plan)
        with path.open('x',encoding='utf8') as f:
            json.dump(dict(rows=rows,sha=digest(rows)),f)
    archive = json.loads(path.read_bytes())
    rows = archive['rows']
    if digest(rows)!=archive['sha']:
        raise ValueError('Archive changed')
    print('news',len(rows),flush=True)
    calendar = broker.calendar(START,THROUGH)
    calls = signals(rows,plan,calendar)
    print('calls',len(calls),'days',len({d for d,s in calls}),flush=True)

    prices = {}
    for symbol in sorted({'SPY'} | {s for d,s in calls}):
        dest = root/(symbol+'.json')
        if not dest.exists():
            data = daily_prices(market.daily_bars(symbol,START,THROUGH+'T23:59:59Z'))
            with dest.open('x',encoding='utf8') as f:
                json.dump(dict(data=data,sha=digest(data)),f)
        record = json.loads(dest.read_bytes())
        if digest(record['data'])!=record['sha']:
            raise ValueError('Bar archive changed')
        prices[symbol] = record['data']
    print(json.dumps(dict(policy=target_policy(plan),news=archive['sha'],prices=digest(prices),
                          results=summarize(calls,prices)),indent=2))
