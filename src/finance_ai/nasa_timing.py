"""Retrospective timing audit of three manually reviewed NASA announcements."""
from contextlib import closing
from datetime import datetime, timedelta
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlencode

from .config import Settings
from .headline_study import measure
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .strategy_experiment import NY, digest
from .timeutils import parse_timestamp, utc_now

# Purposeful case selection after inspecting headlines. No prospective inference.
CASES = {
    '1071361': ('RKLB','Rocket Lab','Geospace Dynamics Constellation'),
    '1067593': ('NOC','Northrop Grumman','SMBA'),
    '1062160': ('VSAT','Viasat','Ka-band'),
}


def match(stories, symbol, issuer, project):
    matches = []
    for row in stories:
        title = row['headline'].casefold().replace('?','-')
        if symbol not in row['symbols'] or not all(t.casefold() in title for t in (issuer,project)):
            continue
        if not any(word in title for word in ('award','contract','select')):
            continue
        created = parse_timestamp(row['created_at'])
        updated = parse_timestamp(row.get('updated_at')) or created
        if not created or updated < created:
            raise ValueError('Invalid news timing')
        matches.append((updated,created))
    return min(matches) if matches else None


def timing(calendar, modified, news):
    ready = modified+timedelta(minutes=15)
    for session in calendar:
        def stamp(field):
            return datetime.fromisoformat(session['date']+'T'+session[field]).replace(tzinfo=NY)
        opening = stamp('open')
        if opening < ready:
            continue
        return dict(session=session['date'],closing=stamp('close').isoformat(),
                    opening=opening.isoformat(),
                    news_before_open=news[0]<=opening if news else None,
                    news_ready_by_open=news[0]+timedelta(minutes=15)<=opening if news else None)
    raise ValueError('Missing next opening')


def audit(row, broker, market, now):
    symbol, issuer, project = CASES[row['external_id']]
    if issuer.casefold() not in broker.asset(symbol)['name'].casefold():
        raise ValueError('Issuer mismatch')
    if not all(t.casefold() in row['summary'].casefold() for t in (issuer,project)):
        raise ValueError('Recheck source attribution')
    published, modified = map(parse_timestamp,(row['published_at'],row['provider_time']))
    if modified < published or modified >= now:
        raise ValueError('Invalid announcement timing')
    start, end = published-timedelta(hours=24), modified+timedelta(hours=48)
    if end > now:
        raise ValueError('Incomplete news window')
    q = urlencode(dict(symbols=symbol,start=start.isoformat(),end=end.isoformat(),limit=50))
    page = market._get('/v1beta1/news?'+q)
    if page.get('next_page_token'):
        raise ValueError('Incomplete search')
    news = match(page['news'],symbol,issuer,project)
    first = modified.astimezone(NY).date()
    calendar = broker.calendar(first.isoformat(),(first+timedelta(days=10)).isoformat())
    session = timing(calendar,modified,news)
    excess,evidence = measure(dict(session,symbol=symbol),market,now)
    return dict(symbol=symbol,source=dict(row),news_digest=digest(page['news']),stories=len(page['news']),
                news_updated=news[0].isoformat() if news else None,
                news_created=news[1].isoformat() if news else None,
                gap_minutes=(news[0]-modified).total_seconds()/60 if news else None,
                **session,excess=excess,evidence=json.loads(evidence))


def main():
    s = Settings.from_env()
    auth = s.alpaca_api_key,s.alpaca_secret_key
    broker,market = AlpacaPaperBroker(*auth),AlpacaMarketData(*auth,'sip')
    with closing(sqlite3.connect(s.database_path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("""SELECT external_id,canonical_url,summary,published_at,provider_time,retrieved_at
            FROM events e JOIN event_versions v ON v.event_id=e.id AND v.version=1
            WHERE e.provider='NASA contracts' ORDER BY published_at""").fetchall()
    selected = [r for r in rows if r['external_id'] in CASES]
    if len(selected)!=len(CASES) or {r['external_id'] for r in selected}!=set(CASES):
        raise ValueError('Missing or duplicated reviewed release')
    now = utc_now()
    report = [audit(row,broker,market,now) for row in selected]
    for result in report:
        print({k:v for k,v in result.items() if k not in ('source','evidence','news_digest')})
    path = Path('research_runs')/('nasa-timing-'+digest(report)[:16]+'.json')
    with path.open('x') as stream:
        json.dump(report,stream,indent=2,allow_nan=False)


if __name__=='__main__':
    main()
