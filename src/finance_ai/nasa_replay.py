"""Retrospective NASA coverage diagnostic. Never writes to the forward ledger."""
from datetime import timedelta
import html
import json
from pathlib import Path
import re

from .config import Settings
from .headline_study import measure
from .nasa_forward import EXCLUDE, recipient
from .nasa_timing import timing
from .providers.alpaca_data import AlpacaMarketData
from .providers.alpaca_paper import AlpacaPaperBroker
from .providers.feeds import fetch_bytes
from .providers.official import NasaContractsAdapter
from .strategy_experiment import NY, digest
from .timeutils import parse_timestamp, utc_now

LOCATION = re.compile(r'\bNASA(?:, on behalf of [^,]{1,120},)? (?:has )?(?:selected|awarded (?:a |the )?contract to) '
                      r'(Rocket Lab USA Inc[.]|Lockheed Martin (?:Corp[.]|Space)) of [A-Za-z .-]+, [A-Za-z ]+, to \w+')


def candidate(row):
    title = html.unescape(row['title']['rendered'])
    if not row['link'].startswith('https://www.nasa.gov/news-release/') or not re.match(
            r'^NASA (?:Awards|Selects|Announces\b.*\bAwards)\b',title,re.I):
        return None
    body = ' '.join(html.unescape(re.sub('<[^>]*>', ' ', row['content']['rendered'])).split())[:6000]
    symbol = recipient(body)
    variant = 'current'
    if not symbol:
        matches = LOCATION.findall(body)
        if len(matches)!=1 or EXCLUDE.search(body):
            return None
        symbol = 'RKLB' if matches[0].startswith('Rocket') else 'LMT'
        variant = 'location'
    published = parse_timestamp(row['date_gmt']+'Z')
    modified = parse_timestamp(row['modified_gmt']+'Z')
    return dict(id=row['id'],symbol=symbol,variant=variant,link=row['link'],
                modified=modified.isoformat(),published=published.isoformat(),
                eligible=published<=modified<=published+timedelta(hours=6))


def main():
    directory = Path('research_runs/nasa-coverage-v1')
    directory.mkdir(parents=True,exist_ok=True)
    rows = []
    for page in range(1,4):
        path = directory/('archive'+(str(page) if page>1 else '')+'.json')
        if not path.exists():
            url = NasaContractsAdapter.source_url.replace('per_page=10','per_page=100')+f'&page={page}'
            raw = fetch_bytes(url,'FinanceAI public research',timeout=15,attempts=1,accept='application/json')
            with path.open('xb') as stream:
                stream.write(raw)
        rows.extend(json.loads(path.read_bytes()))
    if len({r['id'] for r in rows})!=300:
        raise ValueError('Expected 300 distinct search results')
    settings = Settings.from_env()
    auth = settings.alpaca_api_key,settings.alpaca_secret_key
    market = AlpacaMarketData(*auth,feed='sip')
    broker = AlpacaPaperBroker(*auth)
    calls = [c for row in rows if (c:=candidate(row))]
    now = utc_now()
    for call in calls:
        modified = parse_timestamp(call['modified'])
        if call['eligible']:
            day = modified.astimezone(NY).date()
            calendar = broker.calendar(day.isoformat(),(day+timedelta(days=12)).isoformat())
            session = timing(calendar,modified,None)
            result = measure(dict(session,symbol=call['symbol']),market,now)
            if result:
                call.update(session=session['session'],excess=result[0],evidence=json.loads(result[1]))
        print(call['id'],call['variant'],call['symbol'],call['eligible'],call.get('excess'))
    report = dict(inputs=digest(rows),calls=calls)
    with (directory/('review-'+digest(report)[:16]+'.json')).open('x') as stream:
        json.dump(report,stream,allow_nan=False,indent=2)


if __name__=='__main__':
    main()
