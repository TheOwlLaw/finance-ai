"""Read-only ticker attribution audit. Historical news never enters the forward ledger."""
from datetime import timedelta
import json
from pathlib import Path
from urllib.parse import urlencode

from .config import Settings
from .headline_study import rating_change, named_action, POSITIVE, UNCERTAIN
from .providers.alpaca_data import AlpacaMarketData
from .strategy_experiment import digest
from .tagged_news import watchlist
from .timeutils import parse_timestamp


def audit(rows, plan):
    stamps = sorted(parse_timestamp(r['created_at']) for r in rows)
    left = peak = 0
    for i, stamp in enumerate(stamps):
        while stamp-stamps[left]>=timedelta(minutes=15):
            left += 1
        peak = max(peak,i-left+1)
    ratings = dict(upgrade=0, downgrade=0)
    eligible = old = new = 0
    for row in rows:
        tags = row['symbols']
        if len(tags)!=1 or tags[0] not in plan['issuers']:
            continue
        eligible += 1
        text = ' '.join(row['headline'].split())
        change = rating_change(plan, tags[0], text)
        if change:
            ratings[change] += 1
        old += bool(POSITIVE.search(text) and not UNCERTAIN.search(text))
        new += named_action(plan,tags[0],text)
    return dict(unique=len(rows),peak_15_minutes=peak,single_issuer=eligible,v1=old,v2=new, ratings=ratings)


def main():
    plan = json.loads(Path('config/issuer_headline_v2.json').read_text())
    settings = Settings.from_env()
    market = AlpacaMarketData(settings.alpaca_api_key,settings.alpaca_secret_key)
    query = dict(symbols=','.join(sorted(watchlist(Path.cwd()))),limit=50,sort='desc',
                 include_content='false',start='2026-11-15T00:00:00Z',end='2026-12-16T00:00:00Z')
    rows, tokens = {}, set()
    for _ in range(45):
        page = market._get('/v1beta1/news?'+urlencode(query))
        for row in page['news']:
            rows.setdefault(str(row['id']),row)
        token = page.get('next_page_token')
        if not token:
            print(audit(list(rows.values()),plan), digest(rows))
            return
        if token in tokens:
            raise ValueError('News cursor repeated')
        tokens.add(token)
        query['page_token'] = token
    raise ValueError('Incomplete sample at page cap')


if __name__=='__main__':
    main()
