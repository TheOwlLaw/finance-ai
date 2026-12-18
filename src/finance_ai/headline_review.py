"""Prior-session liquidity and issuer-name checks for assigned headlines only."""
from contextlib import closing
from datetime import date, timedelta
from functools import lru_cache
import json
from pathlib import Path
import re
import sqlite3
import sys

from .config import Settings
from .headline_quotes import replay
from .headline_study import active_policies
from .leadership_forward import stamp
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import digest
from .tagged_news import archive_path
from .timeutils import parse_timestamp, utc_now


def named(title, aliases):
    text = ' '.join(title.split())
    return any(re.search(r'(?<!\w)' + re.escape(name) + r'(?!\w)', text, re.I)
               for name in aliases if name)


def windows(calendar, day, now):
    dates = [r['date'] for r in calendar]
    if len(dates) < 6 or dates != sorted(set(dates)) or dates[-1] != day:
        raise ValueError('Incomplete calendar')
    if not stamp(calendar[-2],'close') + timedelta(minutes=16) <= now < stamp(calendar[-1],'open'):
        raise ValueError('Outside premarket review period')
    return calendar[-6:-1]


def display(record):
    data = record['payload']
    if digest(data) != record['sha']:
        raise ValueError('Review changed')
    prior = windows(data['calendar'],data['day'],parse_timestamp(data['checked']))
    rows = []
    for row in data['rows']:
        checks = row['checks']
        if sorted(checks) != [r['date'] for r in prior]:
            raise ValueError('Missing prior session')
        passed = sum(not c['failures'] and set(c['points']) == {'Entry','Recheck','Exit'}
                     for c in checks.values())
        rows.append({'Symbol':row['symbol'], 'Group':row['cohort'],
                     'Issuer name':'Present' if row['named'] else 'Review required',
                     'Prior quote passes':f'{passed}/5', 'Broker asset':row['asset'],
                     'Headline':row['title']})
    return rows


def latest(root):
    paths = list((root/'research_runs/headline-review').glob('*.json'))
    if not paths:
        return None
    day = max(p.name[:10] for p in paths)
    records = [json.loads(p.read_bytes()) for p in paths if p.name[:10]==day]
    record = max(records, key=lambda r: parse_timestamp(r['payload']['checked']))
    if record['payload']['day'] != day:
        raise ValueError('Review date mismatch')
    return day, record['payload']['checked'], display(record)


def main(day):
    cfg = Settings.from_env()
    auth = cfg.alpaca_api_key, cfg.alpaca_secret_key
    broker = AlpacaPaperBroker(*auth)
    market = AlpacaMarketData(*auth, feed='sip')
    market._get = lru_cache(maxsize=256)(market._get)
    start = date.fromisoformat(day)-timedelta(days=16)
    calendar = broker.calendar(start.isoformat(),day)
    now = utc_now()
    prior = windows(calendar, day, now)
    plan = json.loads(Path('config/issuer_headline_v2.json').read_bytes())
    policies = active_policies(plan)
    trial = json.loads(Path('config/paper_trial_v1.json').read_bytes())
    limits = dict(max_age_seconds=trial['max_quote_age_seconds'],
                  max_spread_bps=trial['max_spread_bps'],max_skew_seconds=5)
    uri = archive_path(cfg.database_path).resolve().as_uri()+'?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = [dict(r) for r in db.execute("""SELECT symbol,policy,article,cohort,recorded,title
                FROM headline_calls JOIN stories USING(article,version)
                WHERE session=? ORDER BY article""",(day,)) if r['policy'] in policies]
    if not rows or any(parse_timestamp(r['recorded']) > now for r in rows):
        raise ValueError('Missing or late assignments')
    for row in rows:
        sym = row['symbol']
        asset = broker.asset(sym)
        aliases = plan['names'].get(sym, [])
        if row['cohort']=='SEC 13D':
            aliases = [asset['name'].split(' Common')[0].rstrip('.')]
        row.update(named=named(row['title'],aliases),asset=asset['name'],
                   tradable=asset['tradable'],fractionable=asset['fractionable'])
        row['checks'] = {r['date']:replay(market,sym,stamp(r,'open'),limits) for r in prior}
        print(sym,row['named'],[c['failures'] for c in row['checks'].values()],flush=True)
    checked = utc_now()
    windows(calendar,day,checked)
    payload = dict(day=day,checked=checked.isoformat(),calendar=calendar,rows=rows,limits=limits)
    path = Path('research_runs/headline-review')/(day+'-'+digest(rows)[:16]+'.json')
    path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists():
        with path.open('x') as stream:
            json.dump(dict(payload=payload,sha=digest(payload)),stream,allow_nan=False)
    print(path)


if __name__ == '__main__':
    main(sys.argv[1])
